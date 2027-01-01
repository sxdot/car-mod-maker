"""The [lamps] lines of a finished car's file, as the lamp blocks the app and carkit know, and back."""
import importlib.util
import math
import re

from .project import ProjectError

COUNT = {'faces': 3, 'across': 3, 'test': 3, 'color': 3, 'power': 1, 'fade': 1, 'glow': 1}


def _carkit():
    from .jobs import CARKIT
    spec = importlib.util.spec_from_file_location('carmaker_carkit', CARKIT)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def _block(text):
    """One lamp as a block, or as raw text when it has something the app does not know."""
    w, b = text.split(), {}
    try:
        b['at'] = [[float(x) for x in w[:3]]]
        i = 3
        while i < len(w):
            k = w[i]; i += 1
            n = COUNT.get(k) or next((j for j in range(3) if i + j >= len(w) or not re.fullmatch(r'[-+.\d][-+.\deE]*', w[i + j])), 3)
            v = [float(x) for x in w[i:i + n]]; i += n
            if k not in COUNT and k not in ('scale', 'ring') or len(v) < n or not v or not all(map(math.isfinite, v)):
                return dict(raw=text)
            b[k] = v if n > 1 else v[0]
        if not {'faces', 'color', 'power'} <= set(b) or len(b['at'][0]) < 3:
            return dict(raw=text)
        b['power'] = int(b['power']); b.setdefault('scale', 1)
        for k in ('fade', 'glow'):
            if k in b:
                b[k] = bool(b[k])
        if 'ring' in b:
            b['ring'] = [b['ring'][0], int(b['ring'][1])] if isinstance(b['ring'], list) else b['ring']
        if 'test' in b:         # a place ahead of the lamp: kept as how far ahead it lies
            d = [t - p for t, p in zip(b['test'], b['at'][0])]; f = b['faces']
            k = sum(x * y for x, y in zip(d, f)) / (sum(x * x for x in f) or 1)
            if any(abs(x - k * y) > 0.004 for x, y in zip(d, f)):
                return dict(raw=text)
            b['test'] = round(k, 4)
    except (ValueError, IndexError):
        return dict(raw=text)
    return b


def _other_side(b):
    flip = lambda v: [-v[0], *v[1:]]
    return {**b, 'at': [flip(b['at'][0])], 'faces': flip(b['faces']), **({'across': [-b['across'][0], *b['across'][1:]]} if 'across' in b else {})}


def _same(a, b):
    return a.keys() == b.keys() and all(a[k] == b[k] or k in ('at', 'faces', 'across') and all(abs(x - y) < 0.0015 for x, y in zip(*[(v[0] if k == 'at' else v) for v in (a[k], b[k])])) for k in a)


def read(lamps):
    out = {}
    for kind in ('head', 'tail', 'brake'):
        rows, left = [], [_block(x.strip()) for x in str(lamps.get(kind) or '').split(',') if x.strip()]
        while left:
            b = left.pop(0)
            if 'raw' not in b:
                x = b['at'][0][0]
                twin = next((t for t in left if 'raw' not in t and abs(x) > 1e-3 and _same(_other_side(b), t)), None)
                if twin:
                    left.remove(twin); b = b if x > 0 else twin
                elif abs(x) > 1e-3:
                    b['mirror'] = False
            rows.append(b)
        if rows:
            out[kind] = rows
    return out


def write(blocks):
    try:
        return _carkit().lamp_lines(blocks)
    except SystemExit as e:
        raise ProjectError(str(e).removeprefix('carkit: ')) from e
