# Car Mod Maker (Blender), after carkit's inspect: gives every material of a part a part of its own (so a wheel whose
# tyre and rim are one object can still be told apart), refreshes work/inspection.json, and writes work/view.glb, a light
# copy with small pictures for the 3D view.
# work/splits.json, when there, says which one-piece wheels to cut into tyre and rim (see split_wheels.py).
# Run: blender -b --factory-startup -t 4 --python export_view.py -- <project>/work <split: 0|1>
import bpy, json, os, pathlib, sys
sys.stdout.reconfigure(errors='replace'); sys.stderr.reconfigure(errors='replace')

W = pathlib.Path(sys.argv[sys.argv.index('--') + 1]); SPLIT = sys.argv[sys.argv.index('--') + 2] == '1'
bpy.ops.wm.open_mainfile(filepath=str(W / 'imported.blend'))
sc = bpy.context.scene
for o in list(sc.objects):
    o.hide_viewport = False; o.hide_select = False
    if o.name in bpy.context.view_layer.objects:
        o.hide_set(False)


for o in [o for o in bpy.data.objects if o.get('carmaker_added')]:     # stand-in wheels of the last conversion (own_wheels.py)
    bpy.data.objects.remove(o, do_unlink=True)
for c in bpy.data.collections:     # carkit's shading step needs every part free to be rendered
    c.hide_render = False


def meshes():
    return [o for o in sc.objects if o.type == 'MESH' and o.data.polygons]


if SPLIT:
    for o in meshes():
        if len({p.material_index for p in o.data.polygons}) < 2:
            continue
        base = o.name[:36]
        if o.data.users > 1:
            o.data = o.data.copy()
        bpy.ops.object.select_all(action='DESELECT')
        o.select_set(True); bpy.context.view_layer.objects.active = o
        before = set(sc.objects)
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.separate(type='MATERIAL'); bpy.ops.object.mode_set(mode='OBJECT')
        for x in [o, *(set(sc.objects) - before)]:
            slot = x.material_slots[x.data.polygons[0].material_index].material if x.material_slots else None
            x.name = f'{base}|{slot.name[:20] if slot else "none"}'
    bpy.ops.wm.save_as_mainfile(filepath=str(W / 'imported.blend'))

if (W / 'splits.json').is_file():
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import split_wheels
    split_wheels.run(W / 'splits.json', sc)
    bpy.ops.wm.save_as_mainfile(filepath=str(W / 'imported.blend'))

f = W / 'inspection.json'
info = json.loads(f.read_text(encoding='utf-8'))
rows = []
for o in meshes():
    p = [o.matrix_world @ v.co for v in o.data.vertices]
    rows.append(dict(name=o.name, lo=[round(min(v[i] for v in p), 5) for i in range(3)], hi=[round(max(v[i] for v in p), 5) for i in range(3)],
                     faces=len(o.data.polygons), mats=sorted({o.material_slots[p.material_index].material.name for p in o.data.polygons
                                                              if p.material_index < len(o.material_slots) and o.material_slots[p.material_index].material}),
                     uv_sets=len(o.data.uv_layers), parent=o.parent.name if o.parent else None))
info['objects'] = rows


def pictured(m):
    """Whether a material's colour comes from a picture, as carkit looks it up."""
    bs = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m.use_nodes and m.node_tree else None
    link = bs.inputs['Base Color'].links if bs else None
    node = link[0].from_node if link else None
    while node is not None and node.type != 'TEX_IMAGE':
        ins = [i for i in node.inputs if i.links]
        node = ins[0].links[0].from_node if ins else None
    return node is not None


for m in bpy.data.materials:
    if m.name in info['materials']:
        info['materials'][m.name]['pictured'] = pictured(m)
f.write_text(json.dumps(info, indent=1), encoding='utf-8')

# place every part by its points alone, as carkit does, so no parent or scale can be lost on the way to the view
for o in meshes():
    mw = o.matrix_world.copy()
    o.data = o.data.copy(); o['mw'] = [x for r in mw for x in r]
for o in meshes():
    from mathutils import Matrix
    v = list(o['mw']); mw = Matrix([v[i:i + 4] for i in (0, 4, 8, 12)]); del o['mw']
    o.modifiers.clear(); o.parent = None; o.data.transform(mw); o.matrix_world = Matrix.Identity(4)
for im in bpy.data.images:
    w, h = im.size
    if max(w, h) > 512:
        k = 512 / max(w, h); im.scale(max(1, round(w * k)), max(1, round(h * k)))
bpy.ops.object.select_all(action='DESELECT')
keep = set(meshes())
for o in sc.objects:
    o.select_set(o in keep)
bpy.ops.export_scene.gltf(filepath=str(W / 'view.glb'), export_format='GLB', export_yup=True, use_selection=True, export_apply=False,
                          export_image_format='AUTO', export_animations=False, export_skins=False, export_morph=False,
                          export_materials='EXPORT')
print('car mod maker: view written', len(rows), 'parts')
sys.stdout.flush()
os._exit(0)
