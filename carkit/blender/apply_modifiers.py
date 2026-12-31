# A .blend is opened as its author left it: with modifiers (Mirror, Subdivision...) still to be applied, and perhaps with
# collections that are switched off. This puts what the modifiers make in the viewport into the meshes, and switches
# everything on, as Blender neither works out nor exports what is off. Only the project's copy is changed.
import bpy


def run():
    sc, layer = bpy.context.scene, bpy.context.view_layer
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')

    def show(c):
        c.exclude = c.hide_viewport = False
        if not c.collection.library:
            c.collection.hide_viewport = False
        for x in c.children:
            show(x)
    for c in layer.layer_collection.children:
        show(c)
    for o in sc.objects:
        if not o.library:
            o.hide_viewport = False
    layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    made, lost = {}, []
    for o in sc.objects:      # all of them first: a modifier may look at another object as it was
        if o.type != 'MESH' or o.library or not (any(m.show_viewport for m in o.modifiers) or o.data.shape_keys):
            continue
        me = bpy.data.meshes.new_from_object(o.evaluated_get(graph), preserve_all_data_layers=True, depsgraph=graph)
        if len(me.polygons) or not len(o.data.polygons):
            made[o] = me
        else:
            lost.append(o.name); bpy.data.meshes.remove(me)      # geometry nodes that give only instances
    for o, me in made.items():
        name = o.data.name
        o.modifiers.clear(); o.data = me; me.name = name
    layer.update()
    if made:
        print(f'carkit: applied the modifiers of {len(made)} objects')
    if lost:
        print('carkit: these modifiers leave nothing to use, so the objects stay as they were: ' + ', '.join(lost))
