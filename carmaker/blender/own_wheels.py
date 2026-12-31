# Car Mod Maker (Blender): wheels that are not in the car's own model.
#   take: reads the wheel model named in work/wheel_job.json, picks out one wheel, turns it to the games' rim frame (axle
#         along x, outer face on x = 0 and looking to +x, radius 1), takes its tyre off, and writes work/wheel.blend, work/wheel.glb
#         (for the 3D view) and work/wheel.json.
#   put:  puts plain tyres at the places in work/wheels_put.json into work/imported.blend, and the rim at the front left, so carkit
#         finds hubs, scale and rim there as on any car. What an earlier run put there goes first.
# Run: blender -b --factory-startup -t 4 --python own_wheels.py -- <project>/work take|put
import bpy, json, math, os, pathlib, re, sys
sys.stdout.reconfigure(errors='replace'); sys.stderr.reconfigure(errors='replace')
import numpy as np
from mathutils import Matrix, Vector
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import split_wheels

ADDED = 'carmaker_added'
W, WHAT = pathlib.Path(sys.argv[sys.argv.index('--') + 1]), sys.argv[sys.argv.index('--') + 2]


def stop(text):
    print('own wheels: ' + text); sys.stdout.flush(); os._exit(3)


def points(objects):
    return np.concatenate([np.array([v.co[:] for v in o.data.vertices], float) for o in objects])


def leave_out(sc):
    """Take out what "put" has added before."""
    for o in [o for o in bpy.data.objects if o.get(ADDED)]:
        me = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if me and not me.users:
            bpy.data.meshes.remove(me)
    for m in [m for m in bpy.data.materials if m.get(ADDED) and not m.users]:
        bpy.data.materials.remove(m)


# ------------------------------------------------------------------ take
def load(src, kn5):
    ext = src.suffix.lower()
    if ext == '.blend':
        bpy.ops.wm.open_mainfile(filepath=str(src))
        sys.path.insert(0, kn5)
        import apply_modifiers
        apply_modifiers.run(); return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if ext in ('.glb', '.gltf'):
        bpy.ops.import_scene.gltf(filepath=str(src))
    elif ext == '.fbx':
        bpy.ops.import_scene.fbx(filepath=str(src))
    elif ext == '.obj':
        bpy.ops.wm.obj_import(filepath=str(src), use_split_groups=True)
    elif ext == '.dae':
        bpy.ops.wm.collada_import(filepath=str(src))
    elif ext == '.kn5':
        sys.path.insert(0, kn5)
        import kn5_source
        kn5_source.load(src)


def axle(p):
    """The axis a round wheel turns about, or None when these points are not one wheel."""
    size = np.ptp(p, axis=0); best = None
    for a in range(3):
        b, c = [i for i in range(3) if i != a]
        big = max(size[b], size[c])
        if big <= 0 or abs(size[b] - size[c]) > 0.07 * big or size[a] > 1.15 * big:
            continue
        q = p[:, [b, c]] - (p[:, [b, c]].min(0) + p[:, [b, c]].max(0)) / 2
        r = np.hypot(*q.T); far = q[r > 0.88 * r.max()]
        if r.max() > 0.55 * big or len(np.unique((np.arctan2(far[:, 1], far[:, 0]) + np.pi) // (np.pi / 8))) < 14:
            continue
        if best is None or size[a] < size[best]:
            best = a
    return best


def one_wheel(objects):
    """(the objects of one wheel, its axle) from a file that may hold a set of them."""
    a = axle(points(objects))
    if a is not None:
        return objects, a
    round_ = [(float(np.ptp(points([o]), axis=0).max()), o, axle(points([o]))) for o in objects if len(o.data.vertices) > 30]
    round_ = [x for x in round_ if x[2] is not None]
    if not round_:
        stop('no wheel was found in this model. It must hold a round wheel that stands straight.')
    size, big, a = max(round_, key=lambda x: x[0])
    if size < 0.35 * np.ptp(points(objects), axis=0).min():
        stop('this looks like something else than a wheel. Choose a model of one wheel, or of a set of wheels.')
    p = points([big]); lo, hi = p.min(0) - 0.04 * size, p.max(0) + 0.04 * size
    lo[a] -= 0.15 * size; hi[a] += 0.15 * size
    return [o for o in objects if (points([o]).min(0) >= lo).all() and (points([o]).max(0) <= hi).all()], a


def loose_tyre(me, pos):
    """True for the faces of a tyre that is a piece of its own: it reaches the wheel's outside and has walls. pos: axle along x."""
    piece = split_wheels.islands(me, pos)
    r = np.hypot(pos[:, 1], pos[:, 2]); r = r / r.max()
    near = np.array([r[list(f.vertices)].min() for f in me.polygons]); far = np.array([r[list(f.vertices)].max() for f in me.polygons])
    x = np.array([[pos[list(f.vertices), 0].min(), pos[list(f.vertices), 0].max()] for f in me.polygons])
    out, wide = np.zeros(len(near), bool), np.ptp(pos[:, 0])
    for k in np.unique(piece):
        m = piece == k
        out[m] = 0.5 < near[m].min() < 0.87 and far[m].max() > 0.97 and x[m, 1].max() - x[m, 0].min() > 0.55 * wide
    return out if out.any() and not out.all() and far[~out].max() < 0.95 else np.zeros(len(near), bool)


def take():
    job = json.loads((W / 'wheel_job.json').read_text(encoding='utf-8'))
    load(pathlib.Path(job['file']), job['kn5'])
    sc = bpy.context.scene
    objects = [o for o in sc.objects if o.type == 'MESH' and o.data.polygons]
    if not objects:
        stop('this file has no 3D model in it.')
    tyre_name, drop = re.compile(job['tyre_name'], re.I), re.compile(job['drop_name'], re.I)
    words = lambda n: re.sub(r'(?<=[a-z])(?=[A-Z])', '_', n)
    for o in objects:
        mw = o.matrix_world.copy()
        o.data = o.data.copy(); o.modifiers.clear()
        if o.data.shape_keys:
            o.shape_key_clear()
        o.parent = None; o.data.transform(mw); o.matrix_world = Matrix.Identity(4)
        if mw.determinant() < 0:
            o.data.flip_normals()
    objects = [o for o in objects if not drop.search(words(o.name))] or objects
    wheel, a = one_wheel(objects)
    turn = {0: Matrix.Identity(4), 1: Matrix.Rotation(-math.pi / 2, 4, 'Z'), 2: Matrix.Rotation(math.pi / 2, 4, 'Y')}[a]
    p = points(wheel); c = (p.min(0) + p.max(0)) / 2
    for o in wheel:
        o.data.transform(turn @ Matrix.Translation(-Vector(c)))

    how, told = job.get('tyre'), 'none'
    if how is None:                      # by name: whole objects, or the faces of a material
        flags = {}
        for o in wheel:
            slots = [bool(m and tyre_name.search(words(m.name))) for m in o.data.materials] or [False]
            whole = bool(tyre_name.search(words(o.name))) and len(slots) == 1
            flags[o] = np.array([whole or slots[min(f.material_index, len(slots) - 1)] for f in o.data.polygons])
        some = np.concatenate(list(flags.values()))
        if some.any() and not some.all():
            told = 'name'
            for o, f in flags.items():
                split_wheels.keep_faces(o, ~f)
            wheel = [o for o in wheel if o.data.polygons]
    bpy.ops.object.select_all(action='DESELECT')
    for o in wheel:
        if o.name not in bpy.context.view_layer.objects:
            sc.collection.objects.link(o)
        o.hide_set(False); o.hide_viewport = False; o.select_set(True)
    bpy.context.view_layer.objects.active = wheel[0]
    if len(wheel) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    if told == 'none' and how != 'none':
        pos = points([o])
        if how is None:
            faces = loose_tyre(o.data, pos)
        else:
            faces, _, how = split_wheels.is_tyre(o.data, pos, 0, None if how == 'best' else float(how))
        if faces.any() and not faces.all():
            told = 'cut' if how else 'piece'
            split_wheels.keep_faces(o, ~faces)
        elif job.get('tyre') is not None:
            stop('nothing is left of the wheel when its tyre is cut off there. Try another place.')
    import bmesh
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS'); bm.to_mesh(o.data); bm.free()

    # which side looks out: spokes and hub sit nearer to the outer face
    p = points([o]); c = (p.min(0) + p.max(0)) / 2; c[0] = 0
    rad = float(np.hypot(p[:, 1] - c[1], p[:, 2] - c[2]).max())
    mid = np.array([f.center[:] for f in o.data.polygons]); area = np.array([f.area for f in o.data.polygons])
    spokes = np.hypot(mid[:, 1] - c[1], mid[:, 2] - c[2]) < 0.6 * rad
    out = (np.average(mid[spokes, 0], weights=area[spokes] + 1e-12) >= (p[:, 0].min() + p[:, 0].max()) / 2) if spokes.any() else True
    if bool(out) == bool(job.get('flip')):
        o.data.transform(Matrix.Rotation(math.pi, 4, 'Z')); c[1] = -c[1]; p = points([o])
    o.data.transform(Matrix.Scale(1 / rad, 4) @ Matrix.Translation((-p[:, 0].max(), -c[1], -c[2])))
    p = points([o])

    used = sorted({f.material_index for f in o.data.polygons}); slots = list(o.data.materials) or [None]
    kept = [slots[min(i, len(slots) - 1)] for i in used]
    index = np.array([used.index(f.material_index) for f in o.data.polygons])
    rows = []; made = []
    for i, m in enumerate(kept):
        m2 = m.copy() if m else bpy.data.materials.new('plain')
        was = m.name if m else 'plain'
        m2.use_nodes = True
        bs = next((n for n in m2.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        rows.append(dict(name=f'own_wheel_{i + 1}', was=was, base=[round(x, 3) for x in bs.inputs['Base Color'].default_value] if bs else None,
                         textured=any(n.type == 'TEX_IMAGE' and n.image for n in m2.node_tree.nodes)))
        made.append(m2)
    o.data.materials.clear()
    for m2, row in zip(made, rows):
        o.data.materials.append(m2)
    o.data.polygons.foreach_set('material_index', index.astype(np.int32)); o.data.update()
    for x in list(bpy.data.objects):
        if x is not o:
            bpy.data.objects.remove(x, do_unlink=True)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    for m2, row in zip(made, rows):
        m2.name = row['name']; m2[ADDED] = True
    for im in bpy.data.images:
        if im.size[0] and not im.packed_file:
            im.pack()
    o.name = o.data.name = 'carmaker rim'; o[ADDED] = True
    tris = sum(len(f.vertices) - 2 for f in o.data.polygons)
    bpy.ops.wm.save_as_mainfile(filepath=str(W / 'wheel.blend'))
    for im in bpy.data.images:
        w, h = im.size
        if max(w, h) > 512:
            k = 512 / max(w, h); im.scale(max(1, round(w * k)), max(1, round(h * k)))
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(W / 'wheel.glb'), export_format='GLB', export_yup=True, use_selection=True, export_image_format='AUTO')
    (W / 'wheel.json').write_text(json.dumps(dict(materials=rows, tyre=told, cut=how if told == 'cut' else None, tris=tris, width=round(float(-p[:, 0].min()), 4)), indent=1), encoding='utf-8')
    print('own wheels: taken', len(rows), 'materials', tris, 'triangles, tyre', told)


# ------------------------------------------------------------------ put
def put():
    job = json.loads((W / 'wheels_put.json').read_text(encoding='utf-8'))
    bpy.ops.wm.open_mainfile(filepath=str(W / 'imported.blend'))
    sc = bpy.context.scene
    leave_out(sc)
    up, front, h = job['up'].lstrip('+'), job['front'].lstrip('+'), math.pi / 2
    # as carkit turns it: up to Z, nose to -Y
    stand = {'z': Matrix.Identity(4), 'y': Matrix.Rotation(h, 4, 'X'), '-y': Matrix.Rotation(-h, 4, 'X'), '-z': Matrix.Rotation(2 * h, 4, 'X'),
             'x': Matrix.Rotation(-h, 4, 'Y'), '-x': Matrix.Rotation(h, 4, 'Y')}[up]
    to = Matrix.Rotation({'-y': 0, 'y': 2 * h, 'x': -h, '-x': h}[front], 4, 'Z') @ stand
    ax = job.get('axles')
    if ax:
        hub = {k: Vector((ax['mid'] + s * ax['side'], -ax[e], ax['height'])) for k, s, e in (('fl', 1, 'front'), ('fr', -1, 'front'), ('rl', 1, 'rear'), ('rr', -1, 'rear'))}
        radius, width = ax['radius'], ax['width']
        n = 48
        ring = [(math.cos(2 * math.pi * i / n) * radius, math.sin(2 * math.pi * i / n) * radius) for i in range(n)]
        verts = [(x, a, b) for x in (-width / 2, width / 2) for a, b in ring]
        faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
        for k, at in hub.items():
            me = bpy.data.meshes.new('carmaker tyre ' + k); me.from_pydata(verts, [], faces)
            me.transform(to.inverted() @ Matrix.Translation(at))
            o = bpy.data.objects.new('carmaker tyre ' + k, me); o[ADDED] = True; sc.collection.objects.link(o)
        axles_apart = abs(ax['front'] - ax['rear']); at = hub['fl']
    else:
        tyres = [o for o in sc.objects if o.name in set(job['tyres'])]
        p = np.concatenate([np.array([(to @ o.matrix_world @ v.co)[:] for v in o.data.vertices]) for o in tyres])
        mid = (p.min(0) + p.max(0)) / 2; q = {}
        for k, s, e in (('fl', 1, -1), ('rl', 1, 1)):
            m = ((p[:, 0] - mid[0]) * s > 0) & ((p[:, 1] - mid[1]) * e > 0)
            if not m.any():
                stop('the tyres are not at the four corners of the car.')
            q[k] = (p[m].min(0), p[m].max(0))
        lo, hi = q['fl']; at = Vector((lo + hi) / 2); radius, width = (hi[2] - lo[2]) / 2, hi[0] - lo[0]
        axles_apart = abs((q['fl'][0] + q['fl'][1] - q['rl'][0] - q['rl'][1])[1]) / 2
    if job.get('rim'):
        r = 0.68 * radius
        if job.get('rim_m') and job.get('wheelbase_m'):
            r = min(0.92 * radius, max(0.45 * radius, job['rim_m'] * axles_apart / job['wheelbase_m']))
        with bpy.data.libraries.load(str(W / 'wheel.blend')) as (there, here):
            here.objects = [n for n in there.objects if n == 'carmaker rim']
        o = here.objects[0]; sc.collection.objects.link(o); o.parent = None; o[ADDED] = True
        o.data.transform(to.inverted() @ Matrix.Translation(at + Vector((width / 2 * 0.92, 0, 0))) @ Matrix.Scale(r, 4)); o.matrix_world = Matrix.Identity(4)
    # a collection the model's author hid would keep its parts out of the shading step
    for c in bpy.data.collections:
        c.hide_render = False
    bpy.ops.wm.save_as_mainfile(filepath=str(W / 'imported.blend'))
    print('own wheels: put', sorted(o.name for o in sc.objects if o.get(ADDED)))


if __name__ == '__main__':
    take() if WHAT == 'take' else put()
    sys.stdout.flush(); os._exit(0)
