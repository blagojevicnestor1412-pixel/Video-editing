"""
KupiMotor – 30 s 9:16 3D reklama.
Proceduralno gradi celu scenu u Blenderu (garaza, hero motocikl, moto salon,
kvadovi, kacige, telefon sa UI aplikacije, zavrsna kartica sa logom),
postavlja kamere, svetla, animaciju i render podesavanja.

Pokretanje:
  blender -b --factory-startup -P build_scene.py -- --out ../build/kupimotor.blend
"""
import bpy, bmesh, math, os, sys, random, glob
from mathutils import Vector, Euler, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ASSETS = os.path.join(ROOT, "assets")

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.join(ROOT, "build", "kupimotor.blend")
if "--out" in argv:
    OUT = os.path.abspath(argv[argv.index("--out") + 1])

FPS = 30
END = 900
ACCENT = (1.0, 0.42, 0.05)        # toplo narandzasto svetlo (scenski akcenat, ne brend boja)
COOL = (0.45, 0.65, 1.0)
random.seed(7)

# --------------------------------------------------------------------------
# reset
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
scn.render.fps = FPS
scn.frame_start, scn.frame_end = 1, END

# --------------------------------------------------------------------------
# helpers
def coll(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or scn.collection).children.link(c)
    return c

def link(obj, c):
    for uc in list(obj.users_collection):
        uc.objects.unlink(obj)
    c.objects.link(obj)
    return obj

def mat_principled(name, color=(0.8, 0.8, 0.8), metal=0.0, rough=0.5, coat=0.0,
                   emit=None, emit_str=0.0, alpha=1.0, transmission=0.0, coat_rough=0.03):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = coat_rough
    if emit is not None:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = emit_str
    if transmission:
        b.inputs["Transmission Weight"].default_value = transmission
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        m.blend_method = "BLEND"
        m.shadow_method = "NONE"
    return m

def mat_emit(name, color, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*color, 1)
    e.inputs["Strength"].default_value = strength
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(e.outputs[0], o.inputs[0])
    return m

def setmat(obj, m):
    obj.data.materials.clear()
    obj.data.materials.append(m)
    return obj

def smooth(obj, angle=40):
    for p in obj.data.polygons:
        p.use_smooth = True
    try:
        obj.data.set_sharp_from_angle(angle=math.radians(angle))
    except Exception:
        pass
    return obj

def bevel(obj, w=0.01, seg=3):
    m = obj.modifiers.new("Bevel", "BEVEL")
    m.width, m.segments, m.limit_method = w, seg, "ANGLE"
    return obj

def subsurf(obj, lv=2):
    m = obj.modifiers.new("Sub", "SUBSURF")
    m.levels, m.render_levels = 1, lv
    return obj

def cube(name, loc, size, m=None, c=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if m: setmat(o, m)
    if c: link(o, c)
    return o

def cyl(name, loc, r, depth, m=None, c=None, rot=(0, 0, 0), verts=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    smooth(o)
    if m: setmat(o, m)
    if c: link(o, c)
    return o

def cyl_between(name, p1, p2, r, m=None, c=None, verts=20):
    p1, p2 = Vector(p1), Vector(p2)
    d = p2 - p1
    o = cyl(name, (p1 + p2) / 2, r, d.length, m, c, verts=verts)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    return o

def sphere(name, loc, scale, m=None, c=None, seg=48, ring=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=ring, radius=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    smooth(o, 80)
    if m: setmat(o, m)
    if c: link(o, c)
    return o

def torus(name, loc, R, r, m=None, c=None, rot=(math.pi / 2, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=64,
                                     minor_segments=20, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    smooth(o, 80)
    if m: setmat(o, m)
    if c: link(o, c)
    return o

def empty(name, loc=(0, 0, 0), c=None):
    o = bpy.data.objects.new(name, None)
    o.location = loc
    (c or scn.collection).objects.link(o)
    return o

def parent(child, par):
    mw = child.matrix_world.copy()
    child.parent = par
    child.matrix_parent_inverse = par.matrix_world.inverted()
    return child

def key(o, f, loc=None, rot=None, scale=None, interp=None):
    if loc is not None:
        o.location = loc; o.keyframe_insert("location", frame=f)
    if rot is not None:
        o.rotation_euler = rot; o.keyframe_insert("rotation_euler", frame=f)
    if scale is not None:
        o.scale = scale if hasattr(scale, "__len__") else (scale,) * 3
        o.keyframe_insert("scale", frame=f)

def keyval(owner, path, f, v):
    setattr(owner, path, v) if not isinstance(owner, bpy.types.NodeSocket) else None
    if isinstance(owner, bpy.types.NodeSocket):
        owner.default_value = v
        owner.keyframe_insert("default_value", frame=f)
    else:
        owner.keyframe_insert(path, frame=f)

def set_interp(obj_or_data, mode="BEZIER", easing=None):
    ad = obj_or_data.animation_data
    if not ad or not ad.action: return
    for fc in ad.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = mode
            if easing: k.easing = easing

def hide_key(o, f, hidden):
    o.hide_render = hidden; o.hide_viewport = hidden
    o.keyframe_insert("hide_render", frame=f)
    o.keyframe_insert("hide_viewport", frame=f)

# --------------------------------------------------------------------------
# materials (zajednicki)
M = {}
M["chrome"]   = mat_principled("Chrome", (0.95, 0.95, 0.97), 1.0, 0.06)
M["alu"]      = mat_principled("BrushedAlu", (0.78, 0.79, 0.8), 1.0, 0.28)
M["darkmetal"]= mat_principled("DarkMetal", (0.04, 0.04, 0.045), 1.0, 0.35)
M["gold"]     = mat_principled("GoldFork", (1.0, 0.68, 0.22), 1.0, 0.18)
M["rubber"]   = mat_principled("Rubber", (0.012, 0.012, 0.012), 0.0, 0.62)
M["carbon"]   = mat_principled("Carbon", (0.02, 0.02, 0.022), 0.2, 0.2, coat=1.0)
M["leather"]  = mat_principled("Leather", (0.025, 0.02, 0.018), 0.0, 0.55)
M["glass"]    = mat_principled("Glass", (0.6, 0.7, 0.8), 0.0, 0.02, alpha=0.25)
M["lens"]     = mat_emit("HeadlightLens", (1.0, 0.95, 0.88), 0.0)
M["tail"]     = mat_emit("TailLight", (1.0, 0.03, 0.02), 6.0)
M["drl"]      = mat_emit("DRL", (0.85, 0.92, 1.0), 12.0)

PAINTS = [
    ("Paint_Red",    (0.55, 0.01, 0.01)),
    ("Paint_Black",  (0.008, 0.008, 0.01)),
    ("Paint_White",  (0.85, 0.85, 0.83)),
    ("Paint_Blue",   (0.01, 0.07, 0.42)),
    ("Paint_Lime",   (0.25, 0.55, 0.02)),
    ("Paint_Orange", (0.9, 0.22, 0.01)),
    ("Paint_Gun",    (0.12, 0.13, 0.14)),
    ("Paint_Sand",   (0.45, 0.36, 0.22)),
]
for n, col in PAINTS:
    M[n] = mat_principled(n, col, 0.55, 0.32, coat=1.0)
M["Paint_MatteBlack"] = mat_principled("Paint_MatteBlack", (0.02, 0.02, 0.022), 0.3, 0.6)

# --------------------------------------------------------------------------
# collections
C_LIB   = coll("LIBRARY")          # izvorni modeli za instanciranje (iskljuceni iz rendera)
C_WORLD = coll("SHOWROOM_WORLD")
C_HERO  = coll("HERO_BIKE", C_WORLD)
C_GAR   = coll("GARAGE", C_WORLD)
C_SHOW  = coll("SHOWROOM", C_WORLD)
C_PHONE = coll("PHONE")
C_END   = coll("ENDCARD")
C_CAM   = coll("CAMERAS")

# --------------------------------------------------------------------------
# MOTOCIKL builder
def wheel(prefix, x, R, width, c, rim_m, disc=True, spokes=5, z=None):
    z = R if z is None else z
    objs = []
    objs.append(torus(prefix + "Tire", (x, 0, z), R - width * 0.55, width * 0.55, M["rubber"], c))
    rim = cyl(prefix + "Rim", (x, 0, z), R - width * 1.05, width * 0.7, rim_m, c, rot=(math.pi / 2, 0, 0), verts=48)
    # izdubi rim: unutrasnji disk tamniji
    objs.append(rim)
    objs.append(cyl(prefix + "Hub", (x, 0, z), 0.05, width * 1.3, M["alu"], c, rot=(math.pi / 2, 0, 0)))
    for i in range(spokes):
        a = i * 2 * math.pi / spokes
        p2 = (x + math.cos(a) * (R - width * 1.1), 0, z + math.sin(a) * (R - width * 1.1))
        s = cyl_between(prefix + "Spoke%d" % i, (x, 0, z), p2, 0.014, rim_m, c, verts=10)
        s.scale = (1, 2.2, 1)
        objs.append(s)
    if disc:
        for side in (-1, 1):
            d = cyl(prefix + "Disc", (x, side * width * 0.62, z), R * 0.52, 0.006, M["alu"], c, rot=(math.pi / 2, 0, 0), verts=48)
            objs.append(d)
            cal = cube(prefix + "Caliper", (x - R * 0.35, side * width * 0.7, z + R * 0.3), (0.09, 0.03, 0.05), M["gold"], c)
            bevel(cal, 0.008)
            objs.append(cal)
    return objs

def make_bike(name, style="naked", paint="Paint_Red", c=None, accent_rim=None):
    """style: naked | sport | adventure"""
    c = c or coll(name, C_LIB)
    root = empty(name + "_ROOT", c=c)
    P = M[paint]
    rimm = M[accent_rim] if accent_rim else M["darkmetal"]
    lift = {"naked": 0.0, "sport": -0.02, "adventure": 0.12}[style]
    Rf = {"naked": 0.33, "sport": 0.32, "adventure": 0.40}[style]
    Rr = {"naked": 0.33, "sport": 0.33, "adventure": 0.37}[style]
    wf = {"naked": 0.12, "sport": 0.12, "adventure": 0.09}[style]
    wr = {"naked": 0.17, "sport": 0.19, "adventure": 0.13}[style]
    xf, xr = 0.74, -0.72
    objs = []
    objs += wheel(name + "_F_", xf, Rf, wf, c, rimm, True, 5 if style != "adventure" else 18)
    objs += wheel(name + "_R_", xr, Rr, wr, c, rimm, False, 5 if style != "adventure" else 18)
    if style == "adventure":  # tanji zbici
        for o in objs:
            if "Spoke" in o.name:
                o.scale = (0.35, 0.35, 1)
    head = Vector((0.45, 0, 0.98 + lift))
    # viljuska
    for s in (-1, 1):
        objs.append(cyl_between(name + "_ForkUp", (head.x, s * 0.085, head.z + 0.05), (0.6, s * 0.085, 0.62 + lift * 0.5), 0.032, M["gold"] if style != "adventure" else M["alu"], c))
        objs.append(cyl_between(name + "_ForkLow", (0.6, s * 0.085, 0.62 + lift * 0.5), (xf, s * 0.085, Rf), 0.024, M["chrome"], c))
    objs.append(cube(name + "_TripleClamp", (head.x + 0.02, 0, head.z + 0.06), (0.08, 0.24, 0.035), M["alu"], c))
    # ram
    pivot = Vector((-0.12, 0, 0.46 + lift * 0.6))
    tail = Vector((-0.55, 0, 0.88 + lift))
    for s in (-1, 1):
        objs.append(cyl_between(name + "_FrameA", (head.x - 0.02, s * 0.06, head.z - 0.04), (pivot.x + 0.05, s * 0.13, pivot.z + 0.18), 0.03, M["darkmetal"] if paint != "Paint_Red" else M["Paint_Red"], c))
        objs.append(cyl_between(name + "_FrameB", (pivot.x + 0.05, s * 0.13, pivot.z + 0.18), (pivot.x, s * 0.12, pivot.z), 0.03, M["darkmetal"], c))
        objs.append(cyl_between(name + "_SubFrame", (pivot.x + 0.02, s * 0.1, pivot.z + 0.22), (tail.x, s * 0.07, tail.z), 0.016, M["darkmetal"], c))
        sw = cyl_between(name + "_Swingarm", (pivot.x, s * 0.12, pivot.z), (xr, s * 0.1, Rr), 0.034, M["alu"], c, verts=12)
        sw.scale = (1, 1.9, 1); objs.append(sw)
    # amortizer
    objs.append(cyl_between(name + "_Shock", (pivot.x - 0.05, 0, pivot.z + 0.04), (pivot.x - 0.2, 0, pivot.z + 0.33), 0.03, M["gold"], c))
    # motor
    eng = cube(name + "_Engine", (0.07, 0, 0.47 + lift * 0.6), (0.42, 0.28, 0.3), M["darkmetal"], c)
    bevel(eng, 0.03, 4); objs.append(eng)
    for s in (-1, 1):
        objs.append(cyl(name + "_Cover", (0.05, s * 0.15, 0.44 + lift * 0.6), 0.12, 0.03, M["alu"], c, rot=(math.pi / 2, 0, 0)))
    cylb = cube(name + "_CylBlock", (0.2, 0, 0.7 + lift * 0.6), (0.24, 0.32, 0.2), M["darkmetal"], c, rot=(0, math.radians(-20), 0))
    bevel(cylb, 0.02); objs.append(cylb)
    for i in range(6):  # rebra hladnjaka
        f = cube(name + "_Fin%d" % i, (0.2 + 0.02 * i, 0, 0.6 + 0.035 * i + lift * 0.6), (0.27, 0.34, 0.008), M["alu"], c, rot=(0, math.radians(-20), 0))
        objs.append(f)
    # hladnjak
    if style != "naked" or True:
        rad = cube(name + "_Radiator", (0.38, 0, 0.66 + lift * 0.6), (0.04, 0.34, 0.24), M["darkmetal"], c, rot=(0, math.radians(-12), 0))
        objs.append(rad)
    # rezervoar
    tank = sphere(name + "_Tank", (0.12, 0, 0.93 + lift), (0.33, 0.17, 0.13), P, c)
    subsurf(tank, 1); objs.append(tank)
    if style == "adventure":
        tank.scale = (1, 1.25, 1.15)
    # sediste + rep
    seat = cube(name + "_Seat", (-0.3, 0, 0.9 + lift), (0.42, 0.24, 0.07), M["leather"], c, rot=(0, math.radians(-4 if style != "sport" else -10), 0))
    bevel(seat, 0.03, 4); smooth(seat); objs.append(seat)
    tl = cube(name + "_TailCowl", (-0.6, 0, 0.94 + lift + (0.05 if style == "sport" else 0)), (0.28, 0.16, 0.08), P, c, rot=(0, math.radians(-14), 0))
    bevel(tl, 0.03, 4); smooth(tl); objs.append(tl)
    objs.append(cube(name + "_TailLight", (-0.745, 0, 0.97 + lift + (0.08 if style == "sport" else 0.03)), (0.01, 0.1, 0.025), M["tail"], c))
    # auspuh
    if style == "sport":
        objs.append(cyl_between(name + "_ExPipe", (0.25, 0.08, 0.38), (-0.25, 0.16, 0.36), 0.03, M["chrome"], c))
        objs.append(cyl_between(name + "_Muffler", (-0.2, 0.17, 0.37), (-0.55, 0.19, 0.5), 0.065, M["carbon"], c, verts=6))
    else:
        objs.append(cyl_between(name + "_ExPipe", (0.25, 0.1, 0.42 + lift), (-0.15, 0.17, 0.42 + lift), 0.032, M["chrome"], c))
        objs.append(cyl_between(name + "_Muffler", (-0.12, 0.18, 0.44 + lift), (-0.55, 0.2, 0.66 + lift), 0.07, M["alu"] if style == "adventure" else M["chrome"], c))
        objs.append(cyl(name + "_MufTip", (-0.56, 0.2, 0.665 + lift), 0.045, 0.02, M["darkmetal"], c, rot=(0, math.radians(90 - 27), 0)))
    # volan
    if style == "sport":
        for s in (-1, 1):
            objs.append(cyl_between(name + "_Clipon", (head.x - 0.02, s * 0.1, head.z + 0.04), (head.x - 0.1, s * 0.3, head.z + 0.02), 0.014, M["darkmetal"], c))
    else:
        hb_z = head.z + (0.14 if style == "naked" else 0.2)
        objs.append(cyl_between(name + "_Bar", (head.x - 0.08, -0.38, hb_z), (head.x - 0.08, 0.38, hb_z), 0.014, M["darkmetal"], c))
        for s in (-1, 1):
            objs.append(cyl(name + "_Grip", (head.x - 0.08, s * 0.35, hb_z), 0.02, 0.12, M["rubber"], c, rot=(math.pi / 2, 0, 0)))
            objs.append(cyl_between(name + "_MirStem", (head.x - 0.06, s * 0.27, hb_z), (head.x - 0.04, s * 0.32, hb_z + 0.17), 0.007, M["darkmetal"], c))
            mir = sphere(name + "_Mirror", (head.x - 0.04, s * 0.33, hb_z + 0.19), (0.02, 0.07, 0.04), M["darkmetal"], c, 16, 8)
            objs.append(mir)
    # far / maska
    light_obj = None
    if style == "naked":
        hl = cyl(name + "_HLHousing", (head.x + 0.14, 0, head.z - 0.02), 0.1, 0.12, M["darkmetal"], c, rot=(0, math.pi / 2, 0), verts=48)
        objs.append(hl)
        light_obj = cyl(name + "_HLLens", (head.x + 0.205, 0, head.z - 0.02), 0.088, 0.015, M["lens"], c, rot=(0, math.pi / 2, 0), verts=48)
        ring = torus(name + "_HLRing", (head.x + 0.205, 0, head.z - 0.02), 0.088, 0.008, M["drl"], c, rot=(0, math.pi / 2, 0))
        objs += [light_obj, ring]
    else:
        fair = sphere(name + "_Fairing", (head.x + 0.05, 0, head.z - 0.08 + (0.05 if style == "adventure" else 0)),
                      (0.36, 0.2, 0.2 if style == "sport" else 0.24), P, c)
        objs.append(fair)
        side = cube(name + "_SidePanel", (0.2, 0, 0.62 + lift), (0.5, 0.36, 0.22), P, c, rot=(0, math.radians(-25), 0))
        bevel(side, 0.05, 4); smooth(side); objs.append(side)
        if style == "sport":
            side.scale = (1, 1, 1)
        for s in (-1, 1):
            l = cube(name + "_HLSlit", (head.x + 0.33, s * 0.085, head.z - 0.07), (0.06, 0.07, 0.02), M["lens"], c, rot=(0, math.radians(-18), s * math.radians(25)))
            objs.append(l)
            if light_obj is None:
                light_obj = l
        ws = cube(name + "_Screen", (head.x + 0.16, 0, head.z + (0.12 if style == "sport" else 0.28)),
                  (0.03, 0.26, 0.2 if style == "sport" else 0.42), M["glass"], c,
                  rot=(0, math.radians(-50 if style == "sport" else -22), 0))
        bevel(ws, 0.03, 3); objs.append(ws)
        if style == "adventure":
            objs.append(cube(name + "_Beak", (head.x + 0.42, 0, head.z - 0.2), (0.25, 0.12, 0.05), P, c, rot=(0, math.radians(20), 0)))
            for s in (-1, 1):
                pan = cube(name + "_Pannier", (-0.55, s * 0.32, 0.72 + lift), (0.42, 0.18, 0.34), M["alu"], c)
                bevel(pan, 0.025, 3); objs.append(pan)
            objs.append(cube(name + "_Skid", (0.07, 0, 0.3 + lift), (0.5, 0.26, 0.03), M["alu"], c))
    for o in objs:
        parent(o, root)
    return root, c

# --------------------------------------------------------------------------
# QUAD builder
def make_quad(name, paint="Paint_Red"):
    c = coll(name, C_LIB)
    root = empty(name + "_ROOT", c=c)
    P = M[paint]
    objs = []
    for x in (-0.55, 0.6):
        for s in (-1, 1):
            R = 0.3
            objs.append(cyl(name + "_Tire", (x, s * 0.5, R), R, 0.24, M["rubber"], c, rot=(math.pi / 2, 0, 0), verts=40))
            objs.append(cyl(name + "_Rim", (x, s * 0.52, R), 0.18, 0.22, M["alu"], c, rot=(math.pi / 2, 0, 0)))
    body = cube(name + "_Body", (0.05, 0, 0.62), (1.25, 0.62, 0.22), P, c)
    bevel(body, 0.08, 4); smooth(body); objs.append(body)
    for x in (-0.55, 0.62):
        f = cube(name + "_Fender", (x, 0, 0.72), (0.6, 1.15, 0.05), P, c)
        bevel(f, 0.05, 3); smooth(f); objs.append(f)
    seat = cube(name + "_Seat", (-0.15, 0, 0.82), (0.6, 0.3, 0.12), M["leather"], c)
    bevel(seat, 0.05, 4); smooth(seat); objs.append(seat)
    objs.append(cube(name + "_Eng", (0.05, 0, 0.42), (0.5, 0.36, 0.3), M["darkmetal"], c))
    objs.append(cyl_between(name + "_Bar", (0.35, -0.38, 1.02), (0.35, 0.38, 1.02), 0.016, M["darkmetal"], c))
    objs.append(cyl_between(name + "_Stem", (0.45, 0, 0.72), (0.35, 0, 1.02), 0.03, M["darkmetal"], c))
    for s in (-1, 1):
        objs.append(cube(name + "_HL", (0.82, s * 0.2, 0.68), (0.02, 0.12, 0.05), M["drl"], c))
    objs.append(cube(name + "_Rack", (0.75, 0, 0.78), (0.3, 0.7, 0.03), M["darkmetal"], c))
    for o in objs:
        parent(o, root)
    return root, c

# --------------------------------------------------------------------------
# KACIGA builder
def make_helmet(name, paint="Paint_Black"):
    c = coll(name, C_LIB)
    root = empty(name + "_ROOT", c=c)
    shell = sphere(name + "_Shell", (0, 0, 0.16), (0.15, 0.13, 0.16), M[paint], c)
    chin = sphere(name + "_Chin", (0.07, 0, 0.06), (0.1, 0.11, 0.07), M[paint], c)
    # vizir: deo sfere
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1, location=(0.004, 0, 0.16))
    vis = bpy.context.active_object
    vis.name = name + "_Visor"
    vis.scale = (0.153, 0.133, 0.163)
    bpy.ops.object.transform_apply(scale=True)
    bm = bmesh.new(); bm.from_mesh(vis.data)
    kill = [v for v in bm.verts if not (v.co.x > 0.06 and -0.02 < v.co.z - 0.16 < 0.075)]
    bmesh.ops.delete(bm, geom=kill, context="VERTS")
    bm.to_mesh(vis.data); bm.free()
    smooth(vis, 80)
    setmat(vis, M["carbon"]); link(vis, c)
    sol = solidify = vis.modifiers.new("S", "SOLIDIFY"); sol.thickness = 0.006
    stripe = sphere(name + "_Stripe", (0, 0, 0.16), (0.152, 0.025, 0.162), M["Paint_White"] if paint != "Paint_White" else M["Paint_Red"], c)
    for o in (shell, chin, vis, stripe):
        parent(o, root)
    return root, c

# --------------------------------------------------------------------------
# izvorni modeli za salon
lib_specs = [
    ("Sport_Red", "sport", "Paint_Red", None), ("Sport_Blue", "sport", "Paint_Blue", "gold"),
    ("Sport_White", "sport", "Paint_White", None), ("Sport_Lime", "sport", "Paint_Lime", None),
    ("Naked_Black", "naked", "Paint_MatteBlack", "gold"), ("Naked_Orange", "naked", "Paint_Orange", None),
    ("Naked_Gun", "naked", "Paint_Gun", None),
    ("Adv_Sand", "adventure", "Paint_Sand", None), ("Adv_White", "adventure", "Paint_White", None),
    ("Adv_Orange", "adventure", "Paint_Orange", None),
]
LIB = {}
for n, st, p, rim in lib_specs:
    r, c = make_bike(n, st, p, accent_rim=rim)
    LIB[n] = c
for n, p in [("Quad_Red", "Paint_Red"), ("Quad_Gun", "Paint_Gun"), ("Quad_Lime", "Paint_Lime")]:
    r, c = make_quad(n, p); LIB[n] = c
for n, p in [("Helmet_Black", "Paint_MatteBlack"), ("Helmet_White", "Paint_White"), ("Helmet_Red", "Paint_Red"),
             ("Helmet_Blue", "Paint_Blue"), ("Helmet_Orange", "Paint_Orange")]:
    r, c = make_helmet(n, p); LIB[n] = c

def instance(cname, loc, rot_z=0.0, parent_obj=None, scale=1.0, c=C_SHOW):
    e = bpy.data.objects.new("inst_" + cname, None)
    e.instance_type = "COLLECTION"
    e.instance_collection = LIB[cname]
    e.location = loc
    e.rotation_euler = (0, 0, rot_z)
    e.scale = (scale,) * 3
    c.objects.link(e)
    if parent_obj:
        e.parent = parent_obj
    return e

# --------------------------------------------------------------------------
# WORLD ROOT – sve sto ulazi u telefon
WROOT = empty("WORLD_ROOT", c=C_WORLD)

# HERO motocikl (pravi objekti, ne instanca)
hero_root, _ = make_bike("Hero", "naked", "Paint_Red", c=C_HERO, accent_rim="gold")
hero_root.parent = WROOT
hero_lens = bpy.data.objects["Hero_HLLens"]
hero_lens.data.materials.clear()
M["hero_lens"] = mat_emit("HeroLens", (1.0, 0.95, 0.85), 0.0)
setmat(hero_lens, M["hero_lens"])
hero_drl = bpy.data.objects["Hero_HLRing"]
M["hero_drl"] = mat_emit("HeroDRL", (0.85, 0.92, 1.0), 0.0)
setmat(hero_drl, M["hero_drl"])
# hero platforma (okretna)
plat_m = mat_principled("Platform", (0.02, 0.02, 0.022), 0.8, 0.25)
hero_plat = cyl("HeroPlatform", (0, 0, -0.03), 1.6, 0.08, plat_m, C_HERO, verts=96)
hero_plat.parent = WROOT
hero_ring_m = mat_emit("HeroRing", ACCENT, 0.0)
hero_ring = torus("HeroRing", (0, 0, 0.012), 1.6, 0.012, hero_ring_m, C_HERO, rot=(0, 0, 0))
hero_ring.parent = WROOT

# far – spot svetlo
bpy.ops.object.light_add(type="SPOT", location=(0.68, 0, 0.96))
hl_spot = bpy.context.active_object; hl_spot.name = "HeadlightSpot"; link(hl_spot, C_HERO)
hl_spot.rotation_euler = (0, math.radians(95), 0)
hl_spot.data.energy = 0
hl_spot.data.color = (1.0, 0.93, 0.82)
hl_spot.data.spot_size = math.radians(38); hl_spot.data.spot_blend = 0.4
hl_spot.data.shadow_soft_size = 0.05
hl_spot.parent = WROOT

# --------------------------------------------------------------------------
# POD (zajednicki): sjajni tamni beton/epoxy
floor_m = bpy.data.materials.new("Floor"); floor_m.use_nodes = True
nt = floor_m.node_tree; b = nt.nodes["Principled BSDF"]
noise = nt.nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 6; noise.inputs["Detail"].default_value = 8
ramp = nt.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].color = (0.012, 0.012, 0.013, 1); ramp.color_ramp.elements[1].color = (0.035, 0.035, 0.037, 1)
nt.links.new(noise.outputs["Fac"], ramp.inputs[0]); nt.links.new(ramp.outputs[0], b.inputs["Base Color"])
rr = nt.nodes.new("ShaderNodeMapRange"); rr.inputs[3].default_value = 0.08; rr.inputs[4].default_value = 0.32
nt.links.new(noise.outputs["Fac"], rr.inputs[0]); nt.links.new(rr.outputs[0], b.inputs["Roughness"])
bmp = nt.nodes.new("ShaderNodeBump"); bmp.inputs["Strength"].default_value = 0.05
nt.links.new(noise.outputs["Fac"], bmp.inputs["Height"]); nt.links.new(bmp.outputs[0], b.inputs["Normal"])
bpy.ops.mesh.primitive_plane_add(size=160, location=(0, 0, -0.07))
floor = bpy.context.active_object; floor.name = "Floor"; setmat(floor, floor_m); link(floor, C_SHOW); floor.parent = WROOT

# --------------------------------------------------------------------------
# GARAZA – zidovi od panela koji se razdvajaju
gar_m = bpy.data.materials.new("GaragePanel"); gar_m.use_nodes = True
nt = gar_m.node_tree; b = nt.nodes["Principled BSDF"]
b.inputs["Metallic"].default_value = 0.7; b.inputs["Roughness"].default_value = 0.55
n2 = nt.nodes.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 3; n2.inputs["Detail"].default_value = 10
r2 = nt.nodes.new("ShaderNodeValToRGB")
r2.color_ramp.elements[0].color = (0.03, 0.028, 0.025, 1); r2.color_ramp.elements[1].color = (0.11, 0.1, 0.09, 1)
nt.links.new(n2.outputs["Fac"], r2.inputs[0]); nt.links.new(r2.outputs[0], b.inputs["Base Color"])
bm2 = nt.nodes.new("ShaderNodeBump"); bm2.inputs["Strength"].default_value = 0.25
nt.links.new(n2.outputs["Fac"], bm2.inputs["Height"]); nt.links.new(bm2.outputs[0], b.inputs["Normal"])

GH, GS = 4.2, 4.5        # visina, poluvelicina garaze
panels = []
def wall_panels(axis, sign, cols=5, rows=3):
    w = 2 * GS / cols; h = GH / rows
    for i in range(cols):
        for j in range(rows):
            u = -GS + w * (i + 0.5); z = h * (j + 0.5) - 0.07
            if axis == "x":
                loc = (sign * GS, u, z); size = (0.12, w - 0.03, h - 0.03)
            else:
                loc = (u, sign * GS, z); size = (w - 0.03, 0.12, h - 0.03)
            p = cube("GPanel", loc, size, gar_m, C_GAR)
            bevel(p, 0.01, 2)
            p.parent = WROOT
            panels.append((p, Vector(loc), axis, sign, i, j))
for ax, sg in (("x", 1), ("x", -1), ("y", 1), ("y", -1)):
    wall_panels(ax, sg)
# plafon
ceil_panels = []
for i in range(4):
    for j in range(4):
        w = 2 * GS / 4
        loc = (-GS + w * (i + 0.5), -GS + w * (j + 0.5), GH - 0.05)
        p = cube("GCeil", loc, (w - 0.03, w - 0.03, 0.1), gar_m, C_GAR)
        p.parent = WROOT
        ceil_panels.append((p, Vector(loc)))
# viseca lampa u garazi
lamp_m = mat_emit("GarageLampTube", (1.0, 0.85, 0.6), 0.0)
lamp = cube("GarageLampTube", (0.0, 0, 3.2), (1.2, 0.05, 0.05), lamp_m, C_GAR); lamp.parent = WROOT
bpy.ops.object.light_add(type="AREA", location=(0, 0, 3.15))
garage_lamp = bpy.context.active_object; garage_lamp.name = "GarageLamp"; link(garage_lamp, C_GAR)
garage_lamp.data.shape = "RECTANGLE"; garage_lamp.data.size = 1.2; garage_lamp.data.size_y = 0.1
garage_lamp.data.energy = 0; garage_lamp.data.color = (1.0, 0.8, 0.55); garage_lamp.parent = WROOT
# hladno svetlo kroz "prozor" – volumetrijski zrak
bpy.ops.object.light_add(type="SPOT", location=(-3.6, 3.4, 3.9))
rim = bpy.context.active_object; rim.name = "GarageRimSpot"; link(rim, C_GAR)
rim.data.energy = 900; rim.data.color = COOL; rim.data.spot_size = math.radians(30); rim.data.spot_blend = 0.6
rim.data.shadow_soft_size = 0.2
rim.rotation_euler = (Vector((0.2, 0, 0.6)) - rim.location).to_track_quat("-Z", "Y").to_euler()
rim.parent = WROOT
# alat/rekviziti u garazi
for i in range(3):
    cube("ToolBox", (-3.6, -2.5 + i * 0.9, 0.45), (0.5, 0.75, 1.0), M["Paint_Red"] if i == 1 else M["darkmetal"], C_GAR).parent = WROOT
tire_stack = [torus("SpareTire", (3.5, 3.2, 0.1 + 0.16 * k), 0.28, 0.08, M["rubber"], C_GAR, rot=(0, 0, 0)) for k in range(4)]
for t in tire_stack: t.parent = WROOT

# --------------------------------------------------------------------------
# MOTO SALON
row_specs = [
    (-5.0, ["Sport_Red", "Sport_Blue", "Sport_White", "Sport_Lime"], 0.6),
    (-9.5, ["Naked_Black", "Naked_Orange", "Naked_Gun"], -0.6),
    (5.0, ["Adv_Sand", "Adv_White", "Adv_Orange"], -0.6),
    (9.5, ["Quad_Red", "Quad_Gun", "Quad_Lime"], 0.6),
]
ring_mats = []
pedestal_m = mat_principled("Pedestal", (0.03, 0.03, 0.033), 0.9, 0.18)
showroom_count = 0
for y, names, ang in row_specs:
    for k, x in enumerate(range(-22, 23, 4)):
        if abs(x) < 5 and abs(y) < 6:
            continue
        n = names[k % len(names)]
        ped = cyl("Pedestal", (x, y, -0.03), 1.3, 0.08, pedestal_m, C_SHOW, verts=64); ped.parent = WROOT
        rm = mat_emit("PedRing", ACCENT if (k % 2 == 0) else COOL, 0.0); ring_mats.append(rm)
        rg = torus("PedRing", (x, y, 0.012), 1.3, 0.01, rm, C_SHOW, rot=(0, 0, 0)); rg.parent = WROOT
        instance(n, (x, y, 0), ang + random.uniform(-0.15, 0.15), WROOT)
        showroom_count += 1
# kacige na stubovima
helmets = ["Helmet_Black", "Helmet_White", "Helmet_Red", "Helmet_Blue", "Helmet_Orange"]
for k, x in enumerate([v * 1.6 for v in range(-10, 11)]):
    for y in (-13.0, 13.0):
        st = cube("HelmetStand", (x, y, 0.55), (0.42, 0.42, 1.24), pedestal_m, C_SHOW); st.parent = WROOT
        bevel(st, 0.02)
        top = cube("HelmetStandTop", (x, y, 1.18), (0.44, 0.44, 0.02), mat_emit("StandTop", (1, 1, 1), 2.0) if k % 3 == 0 else pedestal_m, C_SHOW)
        top.parent = WROOT
        instance(helmets[k % 5], (x, y, 1.19), random.uniform(-2.6, -2.0) if y > 0 else random.uniform(0.6, 1.0), WROOT)
        showroom_count += 0
# plafonske svetlosne trake
strip_mats = []
for i, y in enumerate([-11, -7.2, -2.5, 2.5, 7.2, 11]):
    sm = mat_emit("CeilStrip%d" % i, (1.0, 0.96, 0.92), 0.0); strip_mats.append(sm)
    s = cube("CeilStrip", (0, y, 7.0), (60, 0.25, 0.05), sm, C_SHOW); s.parent = WROOT
# zid u pozadini sa vertikalnim LED lamelama
back_m = mat_principled("BackWall", (0.02, 0.02, 0.022), 0.5, 0.4)
for x in (-34, 34):
    w = cube("BackWall", (x, 0, 4), (0.3, 70, 9), back_m, C_SHOW); w.parent = WROOT
for y in (-34, 34):
    w = cube("BackWall", (0, y, 4), (70, 0.3, 9), back_m, C_SHOW); w.parent = WROOT
lamella_mats = []
for k in range(-16, 17, 2):
    lm = mat_emit("Lamella", ACCENT if k % 4 == 0 else (1, 1, 1), 0.0); lamella_mats.append(lm)
    for y in (-33.7, 33.7):
        l = cube("Lamella", (k * 2.0, y, 4), (0.12, 0.05, 7.5), lm, C_SHOW); l.parent = WROOT
# area svetla salona
show_lights = []
for x in (-16, -6, 6, 16):
    for y in (-8, 0, 8):
        bpy.ops.object.light_add(type="AREA", location=(x, y, 6.8))
        L = bpy.context.active_object; L.name = "ShowLight"; link(L, C_SHOW)
        L.data.shape = "RECTANGLE"; L.data.size = 6; L.data.size_y = 1.5
        L.data.energy = 0; L.data.color = (1.0, 0.95, 0.9)
        L.data.use_shadow = (abs(x) == 6 and y == 0)
        L.parent = WROOT
        show_lights.append(L)
# akcentni spotovi na redove
spots = []
for (x, y) in [(-12, -5), (0, -5), (12, -5), (-12, 5), (0, 5), (12, 5), (-6, -9.5), (6, 9.5)]:
    bpy.ops.object.light_add(type="SPOT", location=(x, y + (2 if y < 0 else -2), 6.5))
    S = bpy.context.active_object; S.name = "RowSpot"; link(S, C_SHOW)
    S.data.energy = 0; S.data.spot_size = math.radians(28); S.data.spot_blend = 0.5
    S.data.color = (1.0, 0.75, 0.45) if x <= 0 else (0.75, 0.85, 1.0)
    S.rotation_euler = (Vector((x, y, 0.5)) - S.location).to_track_quat("-Z", "Y").to_euler()
    S.parent = WROOT
    spots.append(S)


# rim svetlo za hero u garazi
bpy.ops.object.light_add(type="AREA", location=(-1.6, 1.4, 2.0))
hero_rim = bpy.context.active_object; hero_rim.name = "HeroRim"; link(hero_rim, C_HERO)
hero_rim.data.energy = 160; hero_rim.data.size = 1.5; hero_rim.data.color = (0.75, 0.85, 1.0)
hero_rim.rotation_euler = (Vector((0.1, 0, 0.8)) - hero_rim.location).to_track_quat("-Z", "Y").to_euler()
hero_rim.parent = WROOT
# svetla iznad kaciga
helmet_lights = []
for y in (-13.0, 13.0):
    for x in (-12, -4, 4, 12):
        bpy.ops.object.light_add(type="AREA", location=(x, y + (1.2 if y < 0 else -1.2), 3.2))
        L = bpy.context.active_object; L.name = "HelmetLight"; link(L, C_SHOW)
        L.data.shape = "RECTANGLE"; L.data.size = 8; L.data.size_y = 0.4; L.data.energy = 0
        L.data.use_shadow = False
        L.rotation_euler = (Vector((x, y, 1.2)) - L.location).to_track_quat("-Z", "Y").to_euler()
        L.parent = WROOT
        helmet_lights.append(L)

print("Salon: %d motora/kvadova + %d kaciga" % (showroom_count, 42))

# --------------------------------------------------------------------------
# TELEFON
PH_W, PH_H, PH_D = 0.78, 1.62, 0.07
PHONE_LOC = Vector((0, -16.2, 2.45))
phone_root = empty("PHONE_ROOT", c=C_PHONE)
frame_m = mat_principled("PhoneTitanium", (0.32, 0.31, 0.3), 1.0, 0.22)
body = cube("PhoneBody", (0, 0, 0), (PH_W, PH_D, PH_H), frame_m, C_PHONE)
bv = body.modifiers.new("Bevel", "BEVEL"); bv.width = 0.11; bv.segments = 12; bv.limit_method = "ANGLE"
bv.angle_limit = math.radians(60)
# samo vertikalne ivice zaobljene velikim radijusom -> uradimo preko bmesh vertex bevel na 2D obliku
bpy.data.objects.remove(body)

def rounded_rect(name, w, h, r, depth=None):
    bm = bmesh.new()
    seg = 10
    pts = []
    for cx, cy, a0 in ((w/2 - r, h/2 - r, 0), (-w/2 + r, h/2 - r, 90), (-w/2 + r, -h/2 + r, 180), (w/2 - r, -h/2 + r, 270)):
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    vs = [bm.verts.new((x, 0, y)) for x, y in pts]
    f = bm.faces.new(vs)
    if depth:
        ex = bmesh.ops.extrude_face_region(bm, geom=[f])
        nv = [g for g in ex["geom"] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=nv, vec=(0, depth, 0))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me)
    # UV (planarno po x/z)
    me.uv_layers.new(name="UV")
    for loop in me.loops:
        co = me.vertices[loop.vertex_index].co
        me.uv_layers[0].data[loop.index].uv = ((co.x + w / 2) / w, (co.z + h / 2) / h)
    return o

body = rounded_rect("PhoneBody", PH_W, PH_H, 0.12, PH_D)
body.location = (0, -PH_D / 2, 0)
C_PHONE.objects.link(body); setmat(body, frame_m)
bevel(body, 0.012, 4); smooth(body, 30)
body.parent = phone_root
bezel = rounded_rect("PhoneBezel", PH_W - 0.03, PH_H - 0.03, 0.105)
bezel.location = (0, -PH_D / 2 - 0.002, 0); C_PHONE.objects.link(bezel)
setmat(bezel, mat_principled("Bezel", (0.0, 0.0, 0.0), 0.0, 0.05, coat=1.0)); bezel.parent = phone_root
screen = rounded_rect("PhoneScreen", PH_W - 0.07, PH_H - 0.07, 0.085)
screen.location = (0, -PH_D / 2 - 0.004, 0); C_PHONE.objects.link(screen); screen.parent = phone_root
# dynamic island
island = rounded_rect("Island", 0.2, 0.055, 0.027)
island.location = (0, -PH_D / 2 - 0.006, PH_H / 2 - 0.09); C_PHONE.objects.link(island)
setmat(island, mat_principled("Island", (0, 0, 0), 0, 0.1)); island.parent = phone_root
for z in (0.35, 0.18):  # bocni tasteri
    btn = cube("PhoneBtn", (PH_W / 2 + 0.005, 0, z), (0.02, 0.03, 0.12), frame_m, C_PHONE); btn.parent = phone_root
# kamera modul na poledjini
cam_mod = rounded_rect("CamModule", 0.32, 0.32, 0.07, 0.015)
cam_mod.location = (-0.16, PH_D / 2 - 0.003, PH_H / 2 - 0.25); C_PHONE.objects.link(cam_mod)
setmat(cam_mod, frame_m); cam_mod.parent = phone_root

# ekran: slike iz assets/app (originalni UI) – ako ih nema, koristi placeholder iz build/
app_imgs = sorted(glob.glob(os.path.join(ASSETS, "app", "*.png")) + glob.glob(os.path.join(ASSETS, "app", "*.jpg")))
if not app_imgs:
    app_imgs = sorted(glob.glob(os.path.join(ROOT, "build", "placeholders", "app_*.png")))
print("App screens:", app_imgs)
scr_m = bpy.data.materials.new("PhoneScreenMat"); scr_m.use_nodes = True
nt = scr_m.node_tree; nt.nodes.clear()
out = nt.nodes.new("ShaderNodeOutputMaterial")
mix_sh = nt.nodes.new("ShaderNodeAddShader")
emis = nt.nodes.new("ShaderNodeEmission")
gloss = nt.nodes.new("ShaderNodeBsdfGlossy"); gloss.inputs["Roughness"].default_value = 0.04
gloss.inputs["Color"].default_value = (0.025, 0.025, 0.025, 1)
nt.links.new(emis.outputs[0], mix_sh.inputs[0]); nt.links.new(gloss.outputs[0], mix_sh.inputs[1])
nt.links.new(mix_sh.outputs[0], out.inputs[0])
# lanac slika: mix po faktorima (do 4 ekrana)
uv = nt.nodes.new("ShaderNodeTexCoord")
prev = None
SCREEN_MIX = []
for i, path in enumerate(app_imgs[:4]):
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(path)
    tex.image.colorspace_settings.name = "sRGB"
    tex.extension = "CLIP"
    nt.links.new(uv.outputs["UV"], tex.inputs[0])
    if prev is None:
        prev = tex.outputs["Color"]
    else:
        mx = nt.nodes.new("ShaderNodeMixRGB"); mx.inputs[0].default_value = 0
        nt.links.new(prev, mx.inputs[1]); nt.links.new(tex.outputs["Color"], mx.inputs[2])
        prev = mx.outputs[0]; SCREEN_MIX.append(mx)
# flash (bela) + crno pre paljenja
flash = nt.nodes.new("ShaderNodeMixRGB"); flash.inputs[0].default_value = 0
flash.inputs[2].default_value = (1, 1, 1, 1)
if prev is not None:
    nt.links.new(prev, flash.inputs[1])
emis_str = emis.inputs["Strength"]; emis_str.default_value = 0
nt.links.new(flash.outputs[0], emis.inputs["Color"])
setmat(screen, scr_m)
SCREEN_FLASH = flash.inputs[0]

phone_root.location = PHONE_LOC + Vector((0, 0, -6))
phone_root.rotation_euler = (math.radians(-6), 0, 0)

# --------------------------------------------------------------------------
# ZAVRSNA KARTICA – logo, slogan, prodavnice
logo_paths = sorted(glob.glob(os.path.join(ASSETS, "logo", "*.png")))
if not logo_paths:
    logo_paths = [os.path.join(ROOT, "build", "placeholders", "logo.png")]

def image_plane(name, path, height, loc, c, emit=1.0):
    img = bpy.data.images.load(path)
    w = height * img.size[0] / img.size[1]
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=(math.pi / 2, 0, 0))
    o = bpy.context.active_object; o.name = name
    o.scale = (w, height, 1); bpy.ops.object.transform_apply(scale=True)
    m = bpy.data.materials.new(name + "_M"); m.use_nodes = True
    m.blend_method = "BLEND"; m.shadow_method = "NONE"
    nt = m.node_tree; nt.nodes.clear()
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = img; t.extension = "CLIP"
    e = nt.nodes.new("ShaderNodeEmission"); e.inputs["Strength"].default_value = emit
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    alpha = nt.nodes.new("ShaderNodeMath"); alpha.operation = "MULTIPLY"; alpha.inputs[1].default_value = 1.0
    o_ = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(t.outputs["Color"], e.inputs["Color"])
    nt.links.new(t.outputs["Alpha"], alpha.inputs[0])
    nt.links.new(alpha.outputs[0], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(e.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], o_.inputs[0])
    setmat(o, m); link(o, c)
    o["fade"] = True
    return o, alpha.inputs[1]

END_CENTER = PHONE_LOC + Vector((0, 0.6, 0.0))
logo, logo_alpha = image_plane("Logo", logo_paths[0], 0.55, END_CENTER + Vector((0, 0, 0.55)), C_END, 1.6)

FONT_B = "/usr/share/fonts/truetype/montserrat/Montserrat-ExtraBold.ttf"
FONT_M = "/usr/share/fonts/truetype/montserrat/Montserrat-SemiBold.ttf"
def text_obj(name, body, size, loc, font, c, color=(1, 1, 1), strength=3.0):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body; cu.align_x = "CENTER"; cu.align_y = "CENTER"; cu.size = size
    cu.font = bpy.data.fonts.load(font)
    cu.extrude = 0.004
    o = bpy.data.objects.new(name, cu); c.objects.link(o)
    o.location = loc; o.rotation_euler = (math.pi / 2, 0, 0)
    m = bpy.data.materials.new(name + "_M"); m.use_nodes = True
    m.blend_method = "BLEND"; m.shadow_method = "NONE"
    nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission"); e.inputs["Color"].default_value = (*color, 1); e.inputs["Strength"].default_value = strength
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader"); mx.inputs[0].default_value = 1
    o_ = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(e.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], o_.inputs[0])
    cu.materials.append(m)
    return o, mx.inputs[0]

t1, t1_a = text_obj("Slogan", "Ceo moto svet\nu tvom džepu.", 0.13, END_CENTER + Vector((0, 0, -0.05)), FONT_B, C_END, strength=4.0)
t2, t2_a = text_obj("CTA", "Preuzmi KupiMotor.", 0.075, END_CENTER + Vector((0, 0, -0.42)), FONT_M, C_END, color=ACCENT, strength=6.0)
badge_paths = sorted(glob.glob(os.path.join(ASSETS, "badges", "*.png")))
if not badge_paths:
    badge_paths = sorted(glob.glob(os.path.join(ROOT, "build", "placeholders", "badge_*.png")))
badges = []
for i, p in enumerate(badge_paths[:2]):
    x = -0.31 if i == 0 else 0.31
    bo, ba = image_plane("Badge%d" % i, p, 0.15, END_CENTER + Vector((x, 0, -0.68)), C_END, 1.2)
    badges.append((bo, ba))
# svetlo za odsjaj logoa – "sweep" traka
sweep_m = mat_emit("Sweep", (1, 1, 1), 0.0)
sweep = cube("LogoSweep", END_CENTER + Vector((-1.2, 0.05, 0.55)), (0.06, 0.005, 0.9), sweep_m, C_END)
sweep.rotation_euler = (0, math.radians(20), 0)

# zvezdani bokeh / prasina u prazni (za segment telefona i kraja)
dust_m = mat_emit("Dust", (1.0, 0.8, 0.6), 4.0)
DUST = coll("DUST")
for i in range(90):
    p = PHONE_LOC + Vector((random.uniform(-4, 4), random.uniform(1.5, 9), random.uniform(-3, 5)))
    s = sphere("Dust", p, (0.012,) * 3, dust_m, DUST, 8, 4)
# tamni "studio" pod za kraj (refleksija telefona)
void_floor = cube("VoidFloor", PHONE_LOC + Vector((0, 4, -1.55)), (30, 30, 0.02), floor_m, C_END)
# kontra svetla za telefon
def area(name, loc, target, energy, color, size=2.0, c=C_PHONE):
    bpy.ops.object.light_add(type="AREA", location=loc)
    L = bpy.context.active_object; L.name = name; link(L, c)
    L.data.energy = energy; L.data.color = color; L.data.size = size
    L.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return L
ph_key = area("PhoneKey", PHONE_LOC + Vector((-2.2, -2.5, 1.8)), PHONE_LOC, 0, (1, 0.95, 0.9), 2.5)
ph_rimL = area("PhoneRimL", PHONE_LOC + Vector((-1.6, 1.4, 0.6)), PHONE_LOC, 0, ACCENT, 1.0)
ph_rimR = area("PhoneRimR", PHONE_LOC + Vector((1.6, 1.4, 0.4)), PHONE_LOC, 0, COOL, 1.0)

# --------------------------------------------------------------------------
# WORLD + render podesavanja
world = bpy.data.worlds.new("World"); scn.world = world; world.use_nodes = True
wn = world.node_tree
bg = wn.nodes["Background"]; bg.inputs["Color"].default_value = (0.0015, 0.0017, 0.002, 1); bg.inputs["Strength"].default_value = 1
vol = wn.nodes.new("ShaderNodeVolumePrincipled")
vol.inputs["Density"].default_value = 0.025
vol.inputs["Anisotropy"].default_value = 0.45
wn.links.new(vol.outputs[0], wn.nodes["World Output"].inputs["Volume"])
VOL_DENS = vol.inputs["Density"]

r = scn.render
r.engine = "BLENDER_EEVEE"
r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, 100
r.film_transparent = False
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGB"
r.image_settings.compression = 15
ee = scn.eevee
ee.taa_render_samples = 8
ee.use_gtao = True; ee.gtao_distance = 0.6
ee.use_bloom = True; ee.bloom_threshold = 0.9; ee.bloom_intensity = 0.06; ee.bloom_radius = 6.0
ee.use_ssr = True; ee.use_ssr_halfres = False; ee.ssr_thickness = 0.3; ee.ssr_quality = 0.5
ee.use_volumetric_lights = True; ee.use_volumetric_shadows = True
ee.volumetric_tile_size = "8"; ee.volumetric_samples = 48; ee.volumetric_end = 60
ee.use_soft_shadows = True; ee.shadow_cube_size = "1024"; ee.shadow_cascade_size = "2048"
ee.use_motion_blur = True; ee.motion_blur_shutter = 0.5; ee.motion_blur_steps = 1
vs = scn.view_settings
vs.view_transform = "AgX"
try:
    vs.look = "AgX - Punchy"
except Exception:
    vs.look = "None"
vs.exposure = 0.0
C_LIB.hide_render = True
bpy.context.view_layer.layer_collection.children["LIBRARY"].exclude = False
bpy.context.view_layer.layer_collection.children["LIBRARY"].hide_viewport = True
for c in C_LIB.children:
    c.hide_render = False
# LIBRARY collection mora biti van scene da instanca ne bi bila dupla: odlinkuj
scn.collection.children.unlink(C_LIB)
# ali ostavi u fajlu (fake user)
C_LIB.use_fake_user = True

# compositor: lens distortion + vinjeta + blagi glow (color grade)
scn.use_nodes = True
ct = scn.node_tree; ct.nodes.clear()
rl = ct.nodes.new("CompositorNodeRLayers")
glare = ct.nodes.new("CompositorNodeGlare"); glare.glare_type = "FOG_GLOW"; glare.quality = "MEDIUM"; glare.mix = -0.85; glare.threshold = 1.2; glare.size = 8
lens = ct.nodes.new("CompositorNodeLensdist"); lens.inputs["Dispersion"].default_value = 0.012; lens.inputs["Distortion"].default_value = -0.008
ell = ct.nodes.new("CompositorNodeEllipseMask"); ell.width = 0.95; ell.height = 0.75
blur = ct.nodes.new("CompositorNodeBlur"); blur.size_x = 200; blur.size_y = 200; blur.filter_type = "FAST_GAUSS"
vmix = ct.nodes.new("CompositorNodeMixRGB"); vmix.blend_type = "MULTIPLY"
vmap = ct.nodes.new("CompositorNodeMapRange"); vmap.inputs[3].default_value = 0.45; vmap.inputs[4].default_value = 1.0
cb = ct.nodes.new("CompositorNodeColorBalance"); cb.correction_method = "LIFT_GAMMA_GAIN"
cb.lift = (0.985, 1.0, 1.025); cb.gamma = (1.0, 0.99, 0.98); cb.gain = (1.04, 1.0, 0.96)
comp = ct.nodes.new("CompositorNodeComposite")
ct.links.new(rl.outputs["Image"], glare.inputs[0])
ct.links.new(glare.outputs[0], lens.inputs[0])
ct.links.new(ell.outputs[0], blur.inputs[0])
ct.links.new(blur.outputs[0], vmap.inputs[0])
ct.links.new(lens.outputs[0], cb.inputs[1])
ct.links.new(cb.outputs[0], vmix.inputs[1])
ct.links.new(vmap.outputs[0], vmix.inputs[2]); vmix.inputs[0].default_value = 1.0
ct.links.new(vmix.outputs[0], comp.inputs[0])

# ==========================================================================
# ANIMACIJA
# --------------------------------------------------------------------------
def ease_all(obj):
    set_interp(obj, "BEZIER")

# A: far se pali (f10..18), lampa u garazi (f50..60), DRL
lens_str = M["hero_lens"].node_tree.nodes["Emission"].inputs["Strength"]
drl_str = M["hero_drl"].node_tree.nodes["Emission"].inputs["Strength"]
for f, v in [(1, 0), (14, 0), (15, 9), (16, 1.5), (18, 9), (19, 4), (22, 12)]:
    keyval(lens_str, None, f, v)
    hl_spot.data.energy = v * 220; hl_spot.data.keyframe_insert("energy", frame=f)
for f, v in [(1, 0), (10, 0), (12, 25)]:
    keyval(drl_str, None, f, v)
for f, v in [(1, 0), (44, 0), (46, 250), (47, 20), (50, 350), (52, 120), (56, 520)]:
    garage_lamp.data.energy = v; garage_lamp.data.keyframe_insert("energy", frame=f)
    keyval(lamp_m.node_tree.nodes["Emission"].inputs["Strength"], None, f, v / 22)
for fc in hl_spot.data.animation_data.action.fcurves:
    for k in fc.keyframe_points: k.interpolation = "CONSTANT"

# B: zidovi se razdvajaju (f124..210) – udar na f121 (4 s)
for p, loc, ax, sg, i, j in panels:
    delay = int(abs(i - 2) * 3 + j * 2 + random.randint(0, 3))
    f0 = 122 + delay
    out = Vector((sg * 1, 0, 0)) if ax == "x" else Vector((0, sg * 1, 0))
    side = Vector((0, (i - 2) * 0.35, 0)) if ax == "x" else Vector(((i - 2) * 0.35, 0, 0))
    key(p, 1, loc=loc, rot=(0, 0, 0))
    key(p, f0, loc=loc, rot=(0, 0, 0))
    key(p, f0 + 6, loc=loc + out * 0.35, rot=(0, 0, 0))           # mehanicki "klik" napolje
    dest = loc + out * random.uniform(22, 34) + side * 8 + Vector((0, 0, random.uniform(2, 9) + j * 2))
    rot = (random.uniform(-1.6, 1.6), random.uniform(-1.6, 1.6), random.uniform(-1.0, 1.0))
    key(p, f0 + 60 + random.randint(0, 15), loc=dest, rot=rot)
    hide_key(p, 1, False); hide_key(p, 215, True)
    ad = p.animation_data.action
    for fc in ad.fcurves:
        kps = fc.keyframe_points
        if len(kps) >= 4:
            kps[2].interpolation = "EXPO"; kps[2].easing = "EASE_IN"
for p, loc in ceil_panels:
    f0 = 124 + random.randint(0, 8)
    key(p, 1, loc=loc, rot=(0, 0, 0)); key(p, f0, loc=loc, rot=(0, 0, 0))
    key(p, f0 + 55, loc=loc + Vector((loc.x * 2.5, loc.y * 2.5, 18)), rot=(random.uniform(-1, 1), random.uniform(-1, 1), 0))
    hide_key(p, 1, False); hide_key(p, 215, True)
for o in (lamp,):
    key(o, 1, loc=o.location.copy()); key(o, 126, loc=o.location.copy()); key(o, 175, loc=o.location + Vector((0, 0, 14)))
    hide_key(o, 1, False); hide_key(o, 215, True)
hide_key(garage_lamp, 1, False); hide_key(garage_lamp, 180, True)
for t in tire_stack + [o for o in C_GAR.objects if o.name.startswith("ToolBox")]:
    key(t, 1, loc=t.location.copy()); key(t, 130, loc=t.location.copy())
    key(t, 190, loc=t.location + Vector((t.location.x * 4, t.location.y * 4, 0)))
    hide_key(t, 1, False); hide_key(t, 215, True)
# rim spot gasi se kada salon upali
rim.data.keyframe_insert("energy", frame=150); rim.data.energy = 0; rim.data.keyframe_insert("energy", frame=200)

# salon svetla – talas paljenja f150..240 (sync sa bitom 0.5 s = 15 f)
for i, L in enumerate(show_lights):
    f0 = 150 + (i % 4) * 15
    L.data.energy = 0; L.data.keyframe_insert("energy", frame=1); L.data.keyframe_insert("energy", frame=f0)
    L.data.energy = 900; L.data.keyframe_insert("energy", frame=f0 + 3)
    L.data.energy = 650; L.data.keyframe_insert("energy", frame=f0 + 8)
for i, sm in enumerate(strip_mats):
    s = sm.node_tree.nodes["Emission"].inputs["Strength"]
    f0 = 150 + i * 8
    keyval(s, None, 1, 0); keyval(s, None, f0, 0); keyval(s, None, f0 + 2, 18); keyval(s, None, f0 + 5, 9)
for i, L in enumerate(helmet_lights):
    f0 = 200 + i * 4
    L.data.energy = 0; L.data.keyframe_insert("energy", frame=1); L.data.keyframe_insert("energy", frame=f0)
    L.data.energy = 700; L.data.keyframe_insert("energy", frame=f0 + 3)
for i, S in enumerate(spots):
    f0 = 165 + i * 6
    S.data.energy = 0; S.data.keyframe_insert("energy", frame=1); S.data.keyframe_insert("energy", frame=f0)
    S.data.energy = 2600; S.data.keyframe_insert("energy", frame=f0 + 2)
for i, rm in enumerate(ring_mats):
    s = rm.node_tree.nodes["Emission"].inputs["Strength"]
    f0 = 175 + (i * 3) % 60
    keyval(s, None, 1, 0); keyval(s, None, f0, 0); keyval(s, None, f0 + 3, 14)
    # puls na bit u segmentu C (svakih 15 f)
    for b in range(300, 481, 15):
        keyval(s, None, b, 22); keyval(s, None, b + 6, 8)
for i, lm in enumerate(lamella_mats):
    s = lm.node_tree.nodes["Emission"].inputs["Strength"]
    f0 = 190 + i * 3
    keyval(s, None, 1, 0); keyval(s, None, f0, 0); keyval(s, None, f0 + 4, 10)
hr = hero_ring_m.node_tree.nodes["Emission"].inputs["Strength"]
keyval(hr, None, 1, 0); keyval(hr, None, 121, 0); keyval(hr, None, 124, 30); keyval(hr, None, 135, 12)
# hero platforma rotira posle otvaranja
key(hero_root, 1, rot=(0, 0, 0)); key(hero_root, 130, rot=(0, 0, 0)); key(hero_root, 480, rot=(0, 0, math.radians(-75)))
for fc in hero_root.animation_data.action.fcurves:
    for k in fc.keyframe_points: k.interpolation = "LINEAR"

# volumetrija: gusca u garazi, redja u salonu, skoro nista u praznom prostoru
for f, v in [(1, 0.06), (130, 0.06), (220, 0.018), (480, 0.018), (600, 0.005), (780, 0.004), (810, 0.002), (900, 0.002)]:
    keyval(VOL_DENS, None, f, v)

# D: transformacija – svet ulazi u ekran (f481..640)
SCR_POS = PHONE_LOC + Vector((0, -PH_D / 2 - 0.05, -0.15))
key(WROOT, 1, loc=(0, 0, 0), rot=(0, 0, 0), scale=1)
key(WROOT, 515, loc=(0, 0, 0), rot=(0, 0, 0), scale=1)
key(WROOT, 535, loc=(0, 0, 0.4), rot=(0, 0, math.radians(-8)), scale=0.92)     # anticipacija
key(WROOT, 565, loc=SCR_POS.lerp(Vector((0, 0, 0.4)), 0.35), rot=(0, 0, math.radians(90)), scale=0.12)
key(WROOT, 600, loc=SCR_POS, rot=(0, 0, math.radians(200)), scale=0.006)
w_ad = WROOT.animation_data.action
for fc in w_ad.fcurves:
    for k in fc.keyframe_points:
        if k.co.x == 565:
            k.interpolation = "EXPO"; k.easing = "EASE_IN"
for o in [WROOT] + list(C_HERO.objects) + list(C_SHOW.objects) + list(C_GAR.objects):
    pass
# sakrij ceo svet posle ulaska (perf + nema artefakata)
for c_ in (C_HERO, C_SHOW, C_GAR):
    c_.hide_render = False
world_objs = [o for o in bpy.data.objects if o.parent == WROOT or o == WROOT]
for o in world_objs:
    if o.animation_data and o.animation_data.action and any(fc.data_path == "hide_render" for fc in o.animation_data.action.fcurves):
        hide_key(o, 600, True)   # panele su vec sakriveni od 215
    else:
        hide_key(o, 1, False); hide_key(o, 601, True)
# veliki elementi (pod, zidovi, lamele, plafon) nestaju pre usisavanja
for o in world_objs:
    if o.name.startswith(("Floor", "BackWall", "Lamella", "CeilStrip")):
        hide_key(o, 548, True)
# svetla salona ugase se u D
for L in show_lights + spots + helmet_lights:
    L.data.keyframe_insert("energy", frame=538); L.data.energy = 0; L.data.keyframe_insert("energy", frame=556)

# telefon uleće (f481..535)
key(phone_root, 1, loc=PHONE_LOC + Vector((0, 0, -6)), rot=(math.radians(-70), math.radians(30), math.radians(-40)))
key(phone_root, 488, loc=PHONE_LOC + Vector((0, 0, -6)), rot=(math.radians(-70), math.radians(30), math.radians(-40)))
key(phone_root, 535, loc=PHONE_LOC + Vector((0, 0, 0.05)), rot=(math.radians(-8), 0, math.radians(4)))
key(phone_root, 600, loc=PHONE_LOC, rot=(math.radians(-6), 0, 0))
# E: blago njihanje + rotacija (f600..780)
key(phone_root, 680, loc=PHONE_LOC + Vector((0, 0, 0.04)), rot=(math.radians(-4), 0, math.radians(-12)))
key(phone_root, 780, loc=PHONE_LOC + Vector((0, 0, 0.02)), rot=(math.radians(-5), 0, math.radians(10)))
# F: telefon se okrece i odlazi dole/iza (f780..810)
key(phone_root, 792, loc=PHONE_LOC + Vector((0, 0.3, 0.1)), rot=(math.radians(-10), 0, math.radians(30)))
key(phone_root, 812, loc=PHONE_LOC + Vector((0, 5, -3.5)), rot=(math.radians(-80), 0, math.radians(160)))
hide_key(phone_root, 1, False); hide_key(phone_root, 813, True)
for o in C_PHONE.objects:
    if o.type == "MESH":
        hide_key(o, 1, False); hide_key(o, 813, True)
# ekran: crno -> flash -> UI (f586..612), smena ekrana na bit
keyval(emis_str, None, 1, 0); keyval(emis_str, None, 540, 0); keyval(emis_str, None, 575, 0.25); keyval(emis_str, None, 598, 6); keyval(emis_str, None, 606, 1.15)
keyval(SCREEN_FLASH, None, 1, 1); keyval(SCREEN_FLASH, None, 600, 1); keyval(SCREEN_FLASH, None, 607, 0)
switch_frames = [660, 705, 745]
for i, mx in enumerate(SCREEN_MIX):
    fs = switch_frames[i] if i < len(switch_frames) else 760
    keyval(mx.inputs[0], None, 1, 0); keyval(mx.inputs[0], None, fs, 0); keyval(mx.inputs[0], None, fs + 6, 1)
# svetla telefona
for L, e in ((ph_key, 220), (ph_rimL, 260), (ph_rimR, 220)):
    L.data.energy = 0; L.data.keyframe_insert("energy", frame=1); L.data.keyframe_insert("energy", frame=520)
    L.data.energy = e; L.data.keyframe_insert("energy", frame=560)
# prasina vidljiva tek od D
hide_key_list = list(DUST.objects)
for o in hide_key_list:
    hide_key(o, 1, True); hide_key(o, 560, False)
    key(o, 560, loc=o.location.copy())
    key(o, 900, loc=o.location + Vector((random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), random.uniform(0.2, 0.7))))
    for fc in o.animation_data.action.fcurves:
        for k in fc.keyframe_points: k.interpolation = "LINEAR"
hide_key(void_floor, 1, True); hide_key(void_floor, 548, False); hide_key(void_floor, 790, True)

# F: logo + tekst (f790..860)
for o in C_END.objects:
    if o.name == "VoidFloor":
        continue
    hide_key(o, 1, True); hide_key(o, 789, False)
key(logo, 1, scale=0.6); key(logo, 795, scale=0.6); key(logo, 818, scale=1.04); key(logo, 840, scale=1.0)
keyval(logo_alpha, None, 1, 0); keyval(logo_alpha, None, 795, 0); keyval(logo_alpha, None, 808, 1)
key(sweep, 1, loc=sweep.location.copy()); key(sweep, 822, loc=sweep.location.copy())
key(sweep, 848, loc=sweep.location + Vector((2.4, 0, 0)))
keyval(sweep_m.node_tree.nodes["Emission"].inputs["Strength"], None, 1, 0)
keyval(sweep_m.node_tree.nodes["Emission"].inputs["Strength"], None, 822, 0)
keyval(sweep_m.node_tree.nodes["Emission"].inputs["Strength"], None, 826, 6)
keyval(sweep_m.node_tree.nodes["Emission"].inputs["Strength"], None, 846, 6)
keyval(sweep_m.node_tree.nodes["Emission"].inputs["Strength"], None, 849, 0)
t1_loc = t1.location.copy()
key(t1, 1, loc=t1_loc + Vector((0, 0, -0.08))); key(t1, 812, loc=t1_loc + Vector((0, 0, -0.08))); key(t1, 830, loc=t1_loc)
keyval(t1_a, None, 1, 0); keyval(t1_a, None, 812, 0); keyval(t1_a, None, 826, 1)
t2_loc = t2.location.copy()
key(t2, 1, loc=t2_loc + Vector((0, 0, -0.06))); key(t2, 832, loc=t2_loc + Vector((0, 0, -0.06))); key(t2, 846, loc=t2_loc)
keyval(t2_a, None, 1, 0); keyval(t2_a, None, 832, 0); keyval(t2_a, None, 844, 1)
for i, (bo, ba) in enumerate(badges):
    keyval(ba, None, 1, 0); keyval(ba, None, 842 + i * 4, 0); keyval(ba, None, 856 + i * 4, 1)
    bl = bo.location.copy()
    key(bo, 1, loc=bl + Vector((0, 0, -0.05))); key(bo, 842 + i * 4, loc=bl + Vector((0, 0, -0.05))); key(bo, 858 + i * 4, loc=bl)
end_glow = area("EndGlow", END_CENTER + Vector((0, 2.5, 0.3)), END_CENTER, 0, ACCENT, 4.0, C_END)
end_glow.data.keyframe_insert("energy", frame=790); end_glow.data.energy = 120; end_glow.data.keyframe_insert("energy", frame=815)

# ==========================================================================
# KAMERE
def make_cam(name, lens=35, fstop=None, focus=None):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.sensor_width = 36; cd.sensor_fit = "AUTO"
    cd.clip_start = 0.02; cd.clip_end = 300
    o = bpy.data.objects.new(name, cd); C_CAM.objects.link(o)
    tgt = empty(name + "_TGT", c=C_CAM)
    tc = o.constraints.new("TRACK_TO"); tc.target = tgt; tc.track_axis = "TRACK_NEGATIVE_Z"; tc.up_axis = "UP_Y"
    if fstop:
        cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop
        cd.dof.focus_object = focus or tgt
    return o, tgt

def path(cam, tgt, pts, interp="BEZIER"):
    """pts: list of (frame, cam_loc, tgt_loc, roll_deg)"""
    for f, cl, tl, roll in pts:
        key(cam, f, loc=cl)
        key(tgt, f, loc=tl)
        cam["roll"] = 0
    for o in (cam, tgt):
        for fc in o.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = interp

# A 1..120 – makro preko detalja hero motora (DOF)
cA, tA = make_cam("CAM_A_Detail", 40, fstop=2.0)
path(cA, tA, [
    (1,   (1.55, -0.62, 1.02), (0.58, 0.0, 0.88), 0),
    (40,  (1.15, -0.78, 1.1), (0.45, 0.0, 0.9), 0),
    (75,  (0.55, -0.95, 1.1), (0.12, 0.0, 0.88), 0),
    (120, (0.45, -1.15, 0.6), (0.0, 0.0, 0.55), 0),
])
# B 121..300 – kran unazad: zidovi pucaju, otkriva se salon
cB, tB = make_cam("CAM_B_Reveal", 24, fstop=5.6)
path(cB, tB, [
    (121, (2.6, -2.4, 0.55), (0.2, 0.0, 0.75), 0),
    (150, (3.0, -3.0, 0.9), (0.1, 0.0, 0.8), 0),
    (230, (6.5, -11.0, 3.6), (0.0, 0.0, 1.0), 0),
    (300, (5.0, -17.0, 5.6), (-2.0, 0.0, 0.8), 0),
])
# C1 301..360 – nisko kroz sport red
cC1, tC1 = make_cam("CAM_C1_Sport", 28, fstop=2.8)
path(cC1, tC1, [
    (301, (-20.0, -7.2, 0.55), (-17.0, -5.0, 0.6), 0),
    (360, (-6.0, -7.0, 0.85), (-3.0, -5.0, 0.6), 0),
], "LINEAR")
# C2 361..420 – adventure + kvadovi, kamera ide suprotno
cC2, tC2 = make_cam("CAM_C2_Adv", 24, fstop=2.8)
path(cC2, tC2, [
    (361, (21.0, 7.2, 1.6), (17.5, 5.0, 0.7), 0),
    (420, (7.0, 7.0, 0.6), (3.0, 9.5, 0.6), 0),
], "LINEAR")
# C3 421..480 – kacige, tracking + uspon
cC3, tC3 = make_cam("CAM_C3_Gear", 35, fstop=2.0)
path(cC3, tC3, [
    (421, (-12.0, -11.6, 1.35), (-9.6, -13.0, 1.35), 0),
    (465, (1.5, -11.6, 1.45), (4.0, -13.0, 1.35), 0),
    (480, (4.0, -10.5, 2.4), (5.0, -6.0, 0.8), 0),
])
# D+E+F 481..900 – nadgled -> telefon -> logo
cD, tD = make_cam("CAM_D_Phone", 35, fstop=2.8)
cD.data.dof.focus_object = None
cD.data.dof.focus_distance = 3.0
path(cD, tD, [
    (481, (0.0, -21.0, 6.0), (0.0, -2.0, 0.6), 0),
    (530, (0.0, -19.6, 3.6), (0.0, -10.0, 1.6), 0),
    (600, (0.0, -18.7, 2.7), PHONE_LOC + Vector((0, 0, 0.02)), 0),
    (780, (0.25, -18.45, 2.62), PHONE_LOC + Vector((0, 0, 0.02)), 0),
    (812, (0.0, -18.4, 2.55), END_CENTER + Vector((0, 0, 0.1)), 0),
    (900, (0.0, -18.15, 2.55), END_CENTER + Vector((0, 0, 0.05)), 0),
])
for f, d in [(481, 18), (530, 6), (600, 2.55), (780, 2.3), (812, 2.6), (900, 2.35)]:
    cD.data.dof.focus_distance = d; cD.data.dof.keyframe_insert("focus_distance", frame=f)
cD.data.dof.aperture_fstop = 2.2

# camera shake (noise) na udarima
def shake(cam, strength=0.02, scale=6):
    if not cam.animation_data: return
    for fc in cam.animation_data.action.fcurves:
        if fc.data_path == "location":
            m = fc.modifiers.new("NOISE"); m.strength = strength; m.scale = scale
            m.phase = random.uniform(0, 100)
shake(cA, 0.006, 25); shake(cB, 0.03, 10); shake(cC1, 0.02, 6); shake(cC2, 0.03, 6); shake(cC3, 0.015, 8)

# rezovi kamera preko markera (na bit)
for f, cam in [(1, cA), (121, cB), (301, cC1), (361, cC2), (421, cC3), (481, cD)]:
    mk = scn.timeline_markers.new(cam.name, frame=f); mk.camera = cam
scn.camera = cA

# --------------------------------------------------------------------------
# 60 FPS: animacija je autorizovana na 30 fps; razvuci sve kljuceve x2
OUT_FPS = 60
if OUT_FPS != FPS:
    k = OUT_FPS / FPS
    def remap(x): return (x - 1) * k + 1
    datas = list(bpy.data.objects) + list(bpy.data.lights) + list(bpy.data.cameras) + \
            list(bpy.data.materials) + list(bpy.data.worlds) + [scn]
    for m in bpy.data.materials:
        if m.node_tree: datas.append(m.node_tree)
    for w in bpy.data.worlds:
        if w.node_tree: datas.append(w.node_tree)
    seen = set()
    for d in datas:
        ad = getattr(d, "animation_data", None)
        if not ad or not ad.action or ad.action.name in seen: continue
        seen.add(ad.action.name)
        for fc in ad.action.fcurves:
            for kp in fc.keyframe_points:
                kp.co.x = remap(kp.co.x)
                kp.handle_left.x = remap(kp.handle_left.x)
                kp.handle_right.x = remap(kp.handle_right.x)
            for mod in fc.modifiers:
                if mod.type == "NOISE": mod.scale *= k
            fc.update()
    for mk in scn.timeline_markers:
        mk.frame = int(remap(mk.frame))
    scn.render.fps = OUT_FPS
    scn.frame_end = int(END * k)
    print("Retimed to", OUT_FPS, "fps,", scn.frame_end, "frames")

os.makedirs(os.path.dirname(OUT), exist_ok=True)
scn.render.filepath = os.path.join(ROOT, "build", "frames", "f_")
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print("SAVED", OUT)
