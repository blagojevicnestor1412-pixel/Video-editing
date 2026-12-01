import bpy, time
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; sc.render.engine = 'CYCLES'
sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
bpy.ops.mesh.primitive_cube_add(size=1); ob = bpy.context.object; ob.scale = (0.6, 1.24, 0.06)
mod = ob.modifiers.new('b', 'BEVEL'); mod.width = 0.04; mod.segments = 8
m = bpy.data.materials.new('m'); m.use_nodes = True; m.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = 1; ob.data.materials.append(m)
bpy.ops.object.light_add(type='AREA', location=(1, -1, 2)); bpy.context.object.data.energy = 500
bpy.ops.object.camera_add(location=(0, -4, 0), rotation=(1.5708, 0, 0)); sc.camera = bpy.context.object
sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.cycles.device = 'CPU'
sc.render.filepath = '/tmp/claude-0/eevee_test.png'
t = time.time(); bpy.ops.render.render(write_still=True); print('RENDER_TIME', time.time() - t)
