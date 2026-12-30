"""Brings found lamps out to the glass. A lamp is found on its reflector or in the middle of its lens, which is behind the
surface one sees; there the games can hide its glow."""
import json
import math
import struct

# metres: how deep a lamp may lie behind its glass, how far before the glass it goes, how near two spots of a kind are one lamp
REACH, GAP, SAME = 0.12, 0.005, 0.06


def surfaces(path):
    """Every triangle of a converted body (glTF frame), as an array (n, 3, 3)."""
    import numpy as np
    d = path.read_bytes(); size = struct.unpack('<I', d[12:16])[0]; j = json.loads(d[20:20 + size]); data = d[28 + size:]

    def acc(i):
        a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]
        n = {'SCALAR': 1, 'VEC3': 3}[a['type']]
        return np.frombuffer(data, {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}[a['componentType']], a['count'] * n,
                             v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, n)
    out = [np.zeros((0, 3, 3))]
    for m in j['meshes']:
        for p in m['primitives']:
            out.append(acc(p['attributes']['POSITION']).astype(float)[acc(p['indices']).reshape(-1, 3)])
    return np.concatenate(out)


def outermost(tri, x, y, z, way):
    """Where a line from (x, y, z) straight ahead (way 1) or back (-1) leaves the car's last surface, or None."""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    det = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    ok = abs(det) > 1e-10
    a, b, c, det = a[ok], b[ok], c[ok], det[ok]
    u = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / det
    v = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / det
    hit = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
    far = ((u * a[:, 2] + v * b[:, 2] + (1 - u - v) * c[:, 2])[hit] - z) * way
    far = far[(far > -0.02) & (far < REACH)]
    return z + way * float(far.max()) if len(far) else None


def fit(lamps, tri):
    """The lamps on their glass, facing straight ahead or back, without spots that say the same thing twice."""
    out = []
    for lamp in lamps:
        if 'raw' in lamp or not lamp.get('at'):
            out.append(lamp); continue
        way = 1 if lamp['at'][0][2] >= 0 else -1
        ends = [outermost(tri, *p, way) for p in lamp['at']]
        if None not in ends:
            lamp = {**lamp, 'at': [[p[0], p[1], round(z + way * GAP, 4)] for p, z in zip(lamp['at'], ends)]}
            if 'ring' not in lamp and 'strip' not in lamp:
                lamp['faces'] = [0, 0, way]
        spot = 'ring' not in lamp and 'strip' not in lamp and len(lamp['at']) == 1
        if spot and any(o['kind'] == lamp['kind'] and 'at' in o and 'ring' not in o and 'strip' not in o and math.dist(o['at'][0], lamp['at'][0]) < SAME
                        for o in out):
            continue
        if isinstance(lamp.get('brake'), dict):
            lamp['brake'] = {**lamp['brake'], 'at': lamp['at'], 'faces': lamp.get('faces', [0, 0, way])}
        out.append(lamp)
    return out
