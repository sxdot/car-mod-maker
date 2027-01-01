"""The textures of a finished car model (.glb) that a livery can cover, read without the game tools.

The games know a texture by a key made from its pixels. This follows their own reader (GT3 Revisited's
formats/model/gltf.cpp, livery_groups and texture_pack.cpp, key_of), so the keys are the ones gt3tool's livery template
gives. Only what a livery needs is read: which pictures the nearest body draws, and where on them."""
import functools
import hashlib
import io
import json
import re
import struct

BLANK = 1024        # the side of the picture for paint without a texture
MOST = 8192
_TYPES = {5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
_COMPS = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


class GlbError(Exception):
    pass


def key_of(rgba):
    """The games' key of a picture: rgba is an array of height x width x 4 bytes."""
    import numpy as np
    h, w = rgba.shape[:2]
    k, prime, full = 14695981039346656037, 1099511628211, (1 << 64) - 1
    for x in (w, h):
        k = ((k ^ x) * prime) & full
    words = np.ascontiguousarray(rgba).view('<u4').reshape(h, w)
    for row in words:
        for x in row.tolist():
            k = ((k ^ x) * prime) & full
    k = ((k ^ (k >> 30)) * 0xBF58476D1CE4E5B9) & full
    k = ((k ^ (k >> 27)) * 0x94D049BB133111EB) & full
    return f'{k ^ (k >> 31):016x}'


@functools.lru_cache(maxsize=4096)
def _known(digest, scale):
    return {}


def _picture(data, scale):
    """(pixels, key) of an embedded PNG as the games decode it."""
    import numpy as np
    from PIL import Image
    if data[:8] != b'\x89PNG\r\n\x1a\n' or len(data) < 33:
        raise GlbError('a texture is not a PNG')
    w, h, depth, kind, _, _, interlace = struct.unpack('>IIBBBBB', data[16:29])
    if interlace or not 0 < w <= MOST or not 0 < h <= MOST or not (depth == 8 or kind == 3 and depth in (1, 2, 4)):
        raise GlbError('a texture is a PNG the games cannot read (it must be 8-bit, not interlaced)')
    with Image.open(io.BytesIO(data)) as im:
        im.load()
        if im.mode != 'P':
            im.info.pop('transparency', None)       # the games take it from palettes only
        rgba = np.array(im.convert('RGBA'))
    if scale != 1:
        rgba[..., :3] = np.minimum(255, np.floor(rgba[..., :3] / np.float32(scale) + 0.5)).astype('u1')
    memo = _known(hashlib.sha256(data).hexdigest(), scale)      # the day and night models mostly share their pictures
    if 'key' not in memo:
        memo['key'] = key_of(rgba)
    return rgba, memo['key']


def _shown(v):
    """glTF's linear colour as the games show it."""
    v = min(1.0, max(0.0, v))
    return 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055


def role_of(name):
    n = name.lower()
    return 'paint' if 'paint' in n or 'body' in n else 'other'


def _lod(name):
    m = re.match(r'lod[ _-]*(\d{1,3})(?![0-9a-z])', name.lower())
    return int(m[1]) if m else None


class _Glb:
    def __init__(self, data):
        if len(data) < 20 or data[:4] != b'glTF' or struct.unpack_from('<I', data, 4)[0] != 2:
            raise GlbError('it is not a binary glTF file (.glb)')
        self.doc, self.bin, at = None, b'', 12
        while at + 8 <= len(data):
            n, kind = struct.unpack_from('<II', data, at)
            body = data[at + 8:at + 8 + n]
            if len(body) < n:
                raise GlbError('the file is cut off')
            if kind == 0x4E4F534A:
                self.doc = json.loads(body)
            elif kind == 0x004E4942:
                self.bin = body
            at += 8 + (n + 3 & ~3)
        if not isinstance(self.doc, dict):
            raise GlbError('the file has no contents')

    def get(self, kind, i):
        rows = self.doc.get(kind) or []
        return rows[i] if isinstance(i, int) and 0 <= i < len(rows) else {}

    def view(self, i):
        v = self.get('bufferViews', i)
        if not v or v.get('buffer', 0) != 0:
            raise GlbError('a part of the file is missing')
        at, n = v.get('byteOffset', 0), v['byteLength']
        if at < 0 or n < 0 or at + n > len(self.bin):
            raise GlbError('a part of the file is missing')
        return self.bin[at:at + n]

    def values(self, i):
        import numpy as np
        a = self.get('accessors', i)
        if not a or 'sparse' in a or a.get('type') not in _COMPS or a.get('componentType') not in _TYPES or 'bufferView' not in a:
            raise GlbError('its shape is stored in a way the games do not read')
        kind, comps, n = np.dtype(_TYPES[a['componentType']]), _COMPS[a['type']], a['count']
        data, step = self.view(a['bufferView']), self.get('bufferViews', a['bufferView']).get('byteStride') or kind.itemsize * comps
        at = a.get('byteOffset', 0)
        if at < 0 or n < 0 or n and at + (n - 1) * step + kind.itemsize * comps > len(data):
            raise GlbError('its shape is cut off')
        if not n:
            return np.zeros((0, comps))
        out = np.ndarray((n, comps), kind, data, at, (step, kind.itemsize)).copy()
        if a.get('normalized') and kind.kind in 'iu':
            out = np.maximum(out / float(np.iinfo(kind).max), -1.0)
        return out


def _bodies(g):
    """The triangle lists of the nearest body."""
    doc, found = g.doc, []

    def extras(x):
        e = (x.get('extras') or {}) if isinstance(x.get('extras'), dict) else {}
        return e.get('gt3r') if isinstance(e.get('gt3r'), dict) else {}

    def visit(n, lod, depth):
        node = g.get('nodes', n)
        if depth > 64:
            raise GlbError('its parts are nested too deep')
        own = extras(node)
        if own.get('colorAnimations') or own.get('carWheel') or node.get('scale') == [0, 0, 0]:
            return
        named = _lod(str(node.get('name') or ''))
        lod = max(int(own['lod']), 0) if 'lod' in own else lod if named is None else named
        if 'mesh' in node:
            found.extend((lod, p) for p in g.get('meshes', node['mesh']).get('primitives', []))
        for c in node.get('children', []):
            visit(c, lod, depth + 1)
    roots = g.get('scenes', doc.get('scene', 0)).get('nodes', []) if doc.get('scenes') else range(len(doc.get('nodes', [])))
    for n in roots:
        if extras(g.get('nodes', n)).get('layer', '') in ('', 'scenery'):
            visit(n, 0, 0)
    nearest = min((lod for lod, _ in found), default=0)
    return [p for lod, p in found if lod == nearest], extras


def textures(data, paint=None):
    """[{key, name, paint, blank, pixels, spots}] of a .glb's bytes, in the file's order. paint: the colour ('#RRGGBB') the
    pictures show on paint. spots: the places on the picture the car uses, to tell whether two cars share a layout."""
    import numpy as np
    try:
        return _textures(_Glb(data), paint, np)
    except (KeyError, TypeError, ValueError, IndexError, AttributeError, struct.error, OSError, OverflowError) as e:
        raise GlbError(f'it could not be read ({type(e).__name__}: {e})') from e


def _textures(g, paint, np):
    parts, extras = _bodies(g)
    white = np.full((1, 1, 4), 255, 'u1')
    pictures, groups, foreign = {}, {}, 0
    colour = [int(paint[i:i + 2], 16) / 255 for i in (1, 3, 5)] if paint else None
    for prim in parts:
        attrs = prim.get('attributes', {})
        if prim.get('mode', 4) != 4 or 'POSITION' not in attrs or 'TEXCOORD_0' not in attrs:
            continue
        mat = g.get('materials', prim.get('material', -1))
        pbr, own, role = mat.get('pbrMetallicRoughness', {}), extras(mat), role_of(str(mat.get('name') or ''))
        base = [float(v) for v in pbr.get('baseColorFactor', [1, 1, 1, 1])][:3]
        base = base if own else [_shown(v) for v in base]
        if role == 'paint' and colour:
            base = colour
        ref = (pbr.get('baseColorTexture') or {}).get('index')
        if ref is None and own:
            continue        # an exported material without a texture draws none
        at, scale, name = -1, float(own.get('texelScale', 1)) if own else 1, ''
        if ref is not None:
            at = g.get('textures', ref).get('source', -1)
            image = g.get('images', at)
            name = str(image.get('name') or '')
            if 'bufferView' not in image or image.get('mimeType', 'image/png') not in ('image/png', ''):
                foreign += at >= 0
                at = -1     # the games show a JPEG or a picture beside the file as white
        if at < 0 and role != 'paint':
            continue
        if (at, scale) not in pictures:
            pictures[at, scale] = _picture(g.view(g.get('images', at)['bufferView']), scale) if at >= 0 else (white, key_of(white))
        pixels, key = pictures[at, scale]
        uv = g.values(attrs['TEXCOORD_0'])[:, :2].astype('f8')
        order = g.values(prim['indices'])[:, 0].astype('i8') if 'indices' in prim else np.arange(len(uv))
        order = order[:len(order) // 3 * 3]
        if not len(order):
            continue
        if order.max() >= len(uv):
            raise GlbError('its shape is damaged')
        uv = np.nan_to_num(uv[order], nan=0, posinf=0, neginf=0).clip(-1e4, 1e4)
        t = uv.reshape(-1, 3, 2)
        a, b = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
        area = float(np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum())
        x = groups.setdefault(key, dict(key=key, uses=[], pixels=pixels, blank=at < 0, spots=[], area=0.0))
        x['uses'].append((role, base, str(mat.get('name') or '') if at < 0 or not name else name))
        x['area'] += area
        q = np.floor((uv % 1.0) * 512).astype('i8')
        x['spots'].append(np.unique(q[:, 0] * 512 + q[:, 1]))
    out = []
    for x in groups.values():
        if x['blank'] and not x['area'] > 1e-4:
            continue        # its places are all one point: there is nothing to paint on
        role, base, name = next((u for u in x['uses'] if u[0] == 'paint'), x['uses'][0])
        rgb = np.minimum(255, np.floor(x['pixels'][..., :3] * np.array(base, 'f4') + 0.5)).clip(0).astype('u1')
        out.append(dict(key=x['key'], name=name, paint=role == 'paint', blank=x['blank'], pixels=rgb, alpha=x['pixels'][..., 3], spots=np.unique(np.concatenate(x['spots']))))
    return out, foreign


def file_name(t, body):
    """The livery picture's name for a texture, as gt3tool's template has it."""
    n = re.sub(r'[^A-Za-z0-9_]+', '-', t['name']).lstrip('-')[:40].strip('-') or 'texture'
    return f'{"body" if body else "part"}-{n}-{t["key"]}.png'


# ---------------------------------------------------------------------------------------------- changing a finished model
def head(file):
    """The contents list of a .glb, without reading the rest of the file."""
    with open(file, 'rb') as f:
        h = f.read(20)
        if len(h) < 20 or h[:4] != b'glTF' or h[16:20] != b'JSON':
            raise GlbError('it is not a binary glTF file (.glb)')
        try:
            doc = json.loads(f.read(struct.unpack_from('<I', h, 12)[0]))
        except ValueError as e:
            raise GlbError('its contents are damaged') from e
    return doc


def _source(tex):
    """The picture a texture uses, also one in a format of its own (WebP)."""
    ext = tex.get('extensions') or {}
    return next((v['source'] for k, v in ext.items() if isinstance(v, dict) and isinstance(v.get('source'), int)), tex.get('source', -1))


def readable(data):
    """Whether the games can read a picture's bytes."""
    if data[:8] != b'\x89PNG\r\n\x1a\n' or len(data) < 33:
        return False
    _, _, depth, kind, _, _, interlace = struct.unpack('>IIBBBBB', data[16:29])
    return not interlace and (depth == 8 or kind == 3 and depth in (1, 2, 4))


def image_bytes(doc, image, view, folder):
    """A picture's bytes: in the file, written into its contents list, or beside it. None when it is not there."""
    import base64
    from pathlib import Path
    from urllib.parse import unquote
    if 'bufferView' in image:
        return view(image['bufferView'])
    uri = str(image.get('uri') or '')
    if uri.startswith('data:'):
        return base64.b64decode(uri.split(',', 1)[-1])
    f = (Path(folder) / unquote(uri)).resolve()
    return f.read_bytes() if uri and f.is_file() and f.is_relative_to(Path(folder).resolve().parent) else None


def unread(file):
    """How many pictures of a model the games show as white or refuse."""
    g, n = _Glb(file.read_bytes()), 0
    for i in {_source(t) for t in g.doc.get('textures', [])} - {-1}:
        image = g.get('images', i)
        data = image_bytes(g.doc, image, g.view, file.parent)
        n += data is None or 'bufferView' not in image or not readable(data)
    return n


def _png(data):
    import io
    from PIL import Image
    with Image.open(io.BytesIO(data)) as im:
        im.load()
        if im.mode.startswith(('I', 'F')):
            import numpy as np
            im = Image.fromarray((np.asarray(im, 'f8') / 257).clip(0, 255).astype('u1'))
        im = im.convert('RGBA' if 'A' in im.getbands() or 'transparency' in im.info else 'RGB')
        out = io.BytesIO()
        im.save(out, 'PNG')
    return out.getvalue()


WORDS = re.compile(r'paint|body|glass|window|chrome|metal|brake|tail|head|lamp|light|drl|livery', re.I)


def _linear(v):
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def remake(data, folder, png=False, materials=None, names=None):
    """The bytes of a .glb with other materials ({name: {role, alpha, color}}; names: the word the games know a role by) and,
    with png, every picture inside it as a PNG the games read. Shapes and everything else stay."""
    try:
        return _remake(data, folder, png, materials or {}, names or {})
    except (KeyError, TypeError, ValueError, IndexError, AttributeError, struct.error, OSError, OverflowError, NotImplementedError) as e:
        raise GlbError(f'it could not be changed ({type(e).__name__}: {e})') from e


def _remake(data, folder, png, materials, names):
    g = _Glb(data)
    doc, views = g.doc, {}
    if png:
        for t in doc.get('textures', []):
            at = _source(t)
            if at != t.get('source', -1):
                t['source'] = at
            for k in [k for k, v in (t.get('extensions') or {}).items() if isinstance(v, dict) and 'source' in v]:
                del t['extensions'][k]
                for listed in ('extensionsUsed', 'extensionsRequired'):
                    if k in doc.get(listed, []):
                        doc[listed].remove(k)
            if t.get('extensions') == {}:
                del t['extensions']
        for image in doc.get('images', []):
            old = image_bytes(doc, image, g.view, folder)
            if old is None or 'bufferView' in image and readable(old) and image.get('mimeType', 'image/png') == 'image/png':
                continue
            if 'bufferView' not in image:
                image['bufferView'] = len(doc.setdefault('bufferViews', []))
                doc['bufferViews'].append(dict(buffer=0, byteOffset=0, byteLength=0))
            views[image['bufferView']] = old if readable(old) else _png(old)
            image['mimeType'] = 'image/png'; image.pop('uri', None)
        for listed in ('extensionsUsed', 'extensionsRequired'):
            if doc.get(listed) == []:
                del doc[listed]
    for m in doc.get('materials', []):
        pick = materials.get(str(m.get('name') or ''))
        if not pick:
            continue
        own = isinstance((m.get('extras') or {}).get('gt3r'), dict)
        role, old = pick.get('role'), str(m.get('name') or '')
        if role in names:
            m['name'] = (names[role] + '_' + re.sub(r'[_ .-]{2,}', '_', WORDS.sub('', old)).strip('_ .-')).rstrip('_')
        pbr = m.setdefault('pbrMetallicRoughness', {})
        factor = [float(v) for v in pbr.get('baseColorFactor', [1, 1, 1, 1])]
        if pick.get('color'):
            rgb = [int(pick['color'][i:i + 2], 16) / 255 for i in (1, 3, 5)]
            factor[:3] = rgb if own else [round(_linear(v), 6) for v in rgb]
            pbr.pop('baseColorTexture', None)
        a = pick.get('alpha')
        if isinstance(a, (int, float)):
            factor[3] = min(1.0, max(0.0, float(a))); m['alphaMode'] = 'BLEND'
        elif a in ('opaque', 'mask', 'texture'):
            factor[3] = 1.0; m['alphaMode'] = {'opaque': 'OPAQUE', 'mask': 'MASK', 'texture': 'BLEND'}[a]
        if m.get('alphaMode') != 'MASK':
            m.pop('alphaCutoff', None)
        pbr['baseColorFactor'] = factor
    if views:       # put the data together again: a new picture is seldom as long as the old one
        new = bytearray()
        for i, v in enumerate(doc['bufferViews']):
            part = views[i] if i in views else g.view(i)
            new += b'\0' * (-len(new) % 4)
            v['byteOffset'], v['byteLength'] = len(new), len(part)
            new += part
        doc['buffers'] = [dict(byteLength=len(new))]
    else:
        new = bytearray(g.bin)
    text = json.dumps(doc, ensure_ascii=False, separators=(',', ':')).encode()
    text += b' ' * (-len(text) % 4); new += b'\0' * (-len(new) % 4)
    return struct.pack('<4sIIII', b'glTF', 2, 28 + len(text) + len(new), len(text), 0x4E4F534A) + text + struct.pack('<II', len(new), 0x004E4942) + bytes(new)
