"""Where the wheels of a model without wheels belong: a guess from its wheel arches. The person moves them if it is off.

All places are in the car's frame, in the model's own unit: x to the car's left, y up, z ahead."""
import math

BINS = 240


def turned(tri, up, front):
    """Triangles of the 3D view (glTF axes) of a model with that up and front axis (Blender's names), in the car's frame."""
    import numpy as np
    h = math.pi / 2

    def rot(axis, a):
        c, s = math.cos(a), math.sin(a)
        return np.array({'x': [[1, 0, 0], [0, c, -s], [0, s, c]], 'y': [[c, 0, s], [0, 1, 0], [-s, 0, c]], 'z': [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[axis])
    lie = rot('x', h)                        # glTF -> Blender: (x, y, z) -> (x, -z, y)
    stand = {'z': np.eye(3), 'y': rot('x', h), '-y': rot('x', -h), '-z': rot('x', 2 * h), 'x': rot('y', -h), '-x': rot('y', h)}[up.lstrip('+')]
    ahead = rot('z', {'-y': 0, 'y': 2 * h, 'x': -h, '-x': h}[front.lstrip('+')])
    return tri @ (lie.T @ ahead @ stand @ lie).T


def _lowest(tri, z0, z1):
    """The car's underside seen from the side: the lowest height in each of the slices from tail to nose."""
    import numpy as np
    out = np.full(BINS, np.inf)
    a = tri[:, [0, 1, 2]].reshape(-1, 3); b = tri[:, [1, 2, 0]].reshape(-1, 3)
    steps = np.clip(np.ceil(abs(b[:, 2] - a[:, 2]) / (z1 - z0) * BINS * 1.5), 1, BINS * 2).astype(int)
    for n in np.unique(steps):
        m = steps == n
        t = np.linspace(0, 1, n + 1)[:, None]
        z = a[m, 2] + (b[m, 2] - a[m, 2]) * t; y = a[m, 1] + (b[m, 1] - a[m, 1]) * t
        np.minimum.at(out, np.clip(((z - z0) / (z1 - z0) * BINS).astype(int), 0, BINS - 1).ravel(), y.ravel())
    return out


def _arch(low, sill, height, a, b):
    """The widest gap in the underside between the slices a and b: (middle, half its width, its top), or None."""
    best = None
    for part in (0.10, 0.06, 0.15):
        up = (low[a:b] > sill + part * height).tolist() + [False]
        start = None
        for i, x in enumerate(up):
            if x and start is None:
                start = i
            elif not x and start is not None:
                if start > 0 and i < b - a and 0.08 <= (i - start) / BINS <= 0.26 and (best is None or i - start > best[1] - best[0]):
                    best = (start, i)
                start = None
        if best:
            break
    if not best:
        return None
    top = sorted(x for x in low[a + best[0]:a + best[1]] if x < math.inf)
    return a + (best[0] + best[1]) / 2, (best[1] - best[0]) / 2, top[int(len(top) * 0.85)] if top else sill + 0.4 * height


def guess(tri):
    """{front, rear, side, height, radius, width}: both axles, how far out the wheels stand, their middle, their size."""
    import numpy as np
    lo, hi = tri.reshape(-1, 3).min(0), tri.reshape(-1, 3).max(0)
    length = float(hi[2] - lo[2])
    # mirrors and aerials must not count: the body's width low down, its height without the topmost bits
    mid = float((lo[0] + hi[0]) / 2)
    y = np.sort(tri[:, :, 1].ravel()); base = float(y[int(len(y) * 0.002)]); height = float(y[int(len(y) * 0.995)]) - base
    c = tri.mean(1)
    below = c[:, 1] < base + 0.5 * height
    wide = float(np.quantile(abs(c[below, 0] - mid), 0.995)) if below.any() else float(hi[0] - lo[0]) / 2
    shell = tri[(abs(c[:, 0] - mid) > 0.72 * wide) & (abs(c[:, 0] - mid) < 1.03 * wide)]
    out = dict(front=float(hi[2]) - 0.19 * length, rear=float(lo[2]) + 0.19 * length)
    radius, top = 0.071 * length, None
    sure = False
    if len(shell):
        low = _lowest(shell, lo[2], hi[2])
        middle = low[int(BINS * 0.42):int(BINS * 0.58)]
        sill = float(np.median(middle[np.isfinite(middle)])) if np.isfinite(middle).any() else base
        found = {k: _arch(low, sill, height, int(BINS * p), int(BINS * q)) for k, p, q in (('rear', 0.03, 0.45), ('front', 0.55, 0.97))}
        for k, x in found.items():
            if x:
                out[k] = float(lo[2]) + (x[0] + 0.0) / BINS * length
        have = [x for x in found.values() if x]
        if have:
            radius = float(np.clip(0.9 * np.mean([x[1] for x in have]) / BINS * length, 0.060 * length, 0.085 * length))
            top = float(np.mean([x[2] for x in have]))
        sure = len(have) == 2
    out['height'] = (top - 1.12 * radius) if top is not None else base + 0.72 * radius
    out['radius'] = radius
    out['width'] = 0.7 * radius
    out['side'] = wide - 0.012 * length - out['width'] / 2
    out['mid'] = mid
    return {k: round(v, 5) for k, v in out.items()}, sure
