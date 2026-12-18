# office.py GLB OUT_FBX MAPJSON ZSCALE_GROUND : office template blocks -> industrial slot names, one FBX
import bpy, sys, json
a = sys.argv[sys.argv.index('--') + 1:]; glb, out, mp, zs = a[0], a[1], json.loads(a[2]), float(a[3])
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=glb)
src = {o.name: o for o in bpy.data.objects if o.type == 'MESH' and o.parent is None}
for o in src.values(): o.name = 'SRC_' + o.name
made = 0; x = 0
for dst, s in mp.items():
    for suf in ('', '_LOD1'):
        o = src.get(s + suf)
        if o is None: print('MISSING', s + suf); continue
        c = o.copy(); c.data = o.data.copy(); bpy.context.scene.collection.objects.link(c); c.name = dst + suf
        c.location = (x, 0, 0) if not suf else (x, 40, 0); x += 15
        if int(dst[1]) <= 3 and zs != 1.0: c.scale = (1, 1, zs)
        for ch in o.children:   # prop anchors
            e = ch.copy(); bpy.context.scene.collection.objects.link(e); e.parent = c; e.matrix_parent_inverse = ch.matrix_parent_inverse.copy()
        made += 1
for o in list(src.values()):
    for ch in list(o.children): bpy.data.objects.remove(ch)
    bpy.data.objects.remove(o)
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
bpy.ops.export_scene.fbx(filepath=out, object_types={'MESH', 'EMPTY'}, add_leaf_bones=False)
print('OFFICE', made, 'blocks ->', out, sorted(o.name for o in bpy.data.objects if o.type == 'MESH')[:6])
