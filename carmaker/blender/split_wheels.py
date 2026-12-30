# Car Mod Maker (Blender): cuts wheels that are one piece into a tyre and a rim. Used by export_view.py.
# splits.json: {"side": 0|1 (the axis the axles run along), "want": {part: cut or null}}; "made" is written back:
# {part: {"cut": share of the wheel's radius where the tyre begins, "tyre": [names], "rim": [names]}}.
# The uncut part stays in the .blend outside the scene, so another cut, or none, can always be made from it.
import json
import bpy
import numpy as np

MARK = 'carmaker_uncut'


def uncut(part):
    return next((o for o in bpy.data.objects if o.get(MARK) == part), None)


def islands(me, pos):
    """The number of each face's loose piece. Corners at one place count as joined: seams in the texture split them."""
    size = float((pos.max(0) - pos.min(0)).max()) or 1.0
    _, same = np.unique(np.round(pos / (size * 1e-5)).astype(np.int64), axis=0, return_inverse=True)
    same = same.reshape(-1); up = list(range(int(same.max()) + 1))

    def top(i):
        while up[i] != i:
            up[i] = up[up[i]]; i = up[i]
        return i
    for f in me.polygons:
        v = [top(int(same[i])) for i in f.vertices]
        for b in v[1:]:
            up[top(b)] = top(v[0])
    return np.array([top(int(same[f.vertices[0]])) for f in me.polygons])


def wheels(mid, pos, side):
    """Which wheel each face belongs to, for a part that holds two or four of them."""
    ahead = 1 - side
    out = np.zeros(len(mid), int)
    lo, hi = pos.min(0), pos.max(0); size = hi - lo
    if size[ahead] > 1.6 * size[2]:
        out += 2 * (mid[:, ahead] > (lo[ahead] + hi[ahead]) / 2)
    if size[side] > 1.3 * size[2]:
        out += mid[:, side] > (lo[side] + hi[side]) / 2
    return out


def best_cut(near, far):
    """The share of the radius that fewest faces cross: wheels are built of rings, and the tyre begins at one of them."""
    c = np.arange(0.56, 0.84, 0.005)
    crossed = np.array([((near < x - 1e-4) & (far > x + 1e-4)).sum() for x in c], float)
    crossed = crossed / max(1.0, len(near)) + 0.35 * np.abs(c - 0.69)     # real tyres begin near there: it settles draws
    return float(c[int(np.argmin(crossed))])


def is_tyre(me, pos, side, cut):
    """(True for each face of a tyre, the cut used or None when loose pieces told tyre and rim apart)."""
    corners = [np.array(f.vertices) for f in me.polygons]
    mid = np.array([pos[c].mean(0) for c in corners])
    which, piece = wheels(mid, pos, side), islands(me, pos)
    out, used = np.zeros(len(mid), bool), []
    flat = [i for i in range(3) if i != side]
    for w in np.unique(which):
        faces = np.flatnonzero(which == w)
        p = pos[np.unique(np.concatenate([corners[i] for i in faces]))][:, flat]
        centre = (p.min(0) + p.max(0)) / 2
        r = np.hypot(*(pos[:, flat] - centre).T); R = r[np.unique(np.concatenate([corners[i] for i in faces]))].max()
        far_out = pos[:, flat][r > 0.9 * R] - centre
        if len(np.unique((np.arctan2(far_out[:, 1], far_out[:, 0]) + np.pi) // (np.pi / 8))) < 14:
            continue        # not round all the way: a caliper or a cover, not a wheel
        near = np.array([r[corners[i]].min() for i in faces]) / R; far = np.array([r[corners[i]].max() for i in faces]) / R
        if cut is None:
            loose = np.zeros(len(faces), bool)
            for k in np.unique(piece[faces]):
                m = piece[faces] == k
                loose[m] = near[m].min() > 0.5 and far[m].max() > 0.9
            # a tyre of its own covers the wheel's outside all by itself
            if loose.any() and not loose.all() and far[~loose].max() < 0.93:
                out[faces] = loose
                continue
        c = cut if cut is not None else best_cut(near, far)
        used.append(c)
        out[faces] = np.array([r[corners[i]].mean() for i in faces]) / R > c
    return out, which, (sum(used) / len(used) if used else None)


def keep_faces(o, keep):
    import bmesh
    bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not keep[f.index]], context='FACES')
    bm.to_mesh(o.data); bm.free()


def run(path, sc):
    job = json.loads(path.read_text(encoding='utf-8'))
    before, made = job.get('made', {}), {}
    for part, was in before.items():                 # first back to the uncut parts
        o = uncut(part)
        if o is None:
            continue
        for name in was['tyre'] + was['rim']:
            if name in bpy.data.objects:
                bpy.data.objects.remove(bpy.data.objects[name])
        del o[MARK]
        o.use_fake_user = False
        sc.collection.objects.link(o); o.name = part
    bpy.context.view_layer.update()
    failed = []
    for part, cut in job['want'].items():
        o = sc.objects.get(part)
        if o is None or o.type != 'MESH':
            failed.append(part); continue
        mw = np.array(o.matrix_world)
        pos = np.array([v.co[:] for v in o.data.vertices]) @ mw[:3, :3].T + mw[:3, 3]
        tyre, which, used = is_tyre(o.data, pos, job['side'], cut)
        if tyre.all() or not tyre.any():
            failed.append(part); continue
        row = made[part] = {'cut': used, 'tyre': [], 'rim': []}
        many = len(np.unique(which)) > 1
        for w in np.unique(which):
            for kind, mask in (('tyre', tyre), ('rim', ~tyre)):
                keep = mask & (which == w)
                if not keep.any():
                    continue
                n = o.copy(); n.data = o.data.copy(); sc.collection.objects.link(n)
                n.name = f'{part[:44]}|{kind}{int(w) + 1 if many else ""}'
                keep_faces(n, keep); row[kind].append(n.name)
        o.use_fake_user = True; o[MARK] = part
        for c in list(o.users_collection):
            c.objects.unlink(o)
        print('split', part, 'loose pieces' if used is None else f'at {used:.3f}', row['tyre'], row['rim'])
    job.update(made=made, failed=failed)
    path.write_text(json.dumps(job, indent=1), encoding='utf-8')
