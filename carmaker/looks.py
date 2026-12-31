"""Liveries and body kits: what GT4 R-Spec shows in the dealer as one car with paint jobs and a kit choice.

A livery is pictures laid over the car's own textures. The games know a texture by a key made from its pixels, so the
names come from gt3tool's livery template (both games use the same). A body kit is a car project of its own; its finished
mod is put into the main car's, and [dealer] kit_of ties the two together."""
import hashlib
import io
import json
import re
import shutil
import zipfile
from pathlib import Path

NAME = re.compile(r'(body|part)-(.+)-([0-9a-f]{16})')
MOST = 2048


def template(p):
    """The pictures of the car's textures: {file name: Path}."""
    d = p.dir / 'work/livery-template'
    return {f.name: f for f in sorted(d.glob('*.png')) if NAME.fullmatch(f.stem)} if d.is_dir() else {}


def textures(p):
    """For the page: the car's textures, those the paint colours first."""
    out = []
    for n, f in template(p).items():
        kind, stem, _ = NAME.fullmatch(f.stem).groups()
        out.append(dict(file=n, name=re.sub(r'-\d+$', '', stem), paint=kind == 'body', at=int(f.stat().st_mtime)))
    return sorted(out, key=lambda t: (not t['paint'], t['name']))


def same(name, names):
    """The texture a livery's picture is for, also after the body was converted again (then the keys differ)."""
    if name in names:
        return name
    want = NAME.fullmatch(Path(name).stem)
    near = [n for n in names if want and NAME.fullmatch(Path(n).stem)[2] == want[2]]
    if not near and want:
        plain = lambda s: re.sub(r'-\d+$', '', s)
        near = [n for n in names if plain(NAME.fullmatch(Path(n).stem)[2]) == plain(want[2])]
    return near[0] if len(near) == 1 else None


def picture(src, like, to):
    """The painted picture in a size the games take: the texture's own, or a whole multiple of it."""
    from PIL import Image
    with Image.open(like) as t:
        w, h = t.size
    with Image.open(src) as im:
        im = im.convert('RGBA' if 'A' in im.getbands() or 'transparency' in im.info else 'RGB')
        n = max(1, min(round(im.width / w), max(1, MOST // max(w, h))))
        if im.size != (w * n, h * n):
            im = im.resize((w * n, h * n), Image.LANCZOS)
        im.save(to)


def bring_picture(home, f, key):
    """Copy a painted picture into the project's folder `home`. Gives its place there. A .dds, as Assetto Corsa's skins are,
    becomes a PNG without its alpha: there that is how the paint shines, and the games would take it for see-through."""
    from PIL import Image
    from .project import ProjectError, slug
    f = Path(f).expanduser()
    try:
        end, data = f.suffix.lower(), None
        with Image.open(f) as im:
            if im.format == 'DDS':
                out = io.BytesIO()
                im.convert('RGB').save(out, 'PNG')
                end, data = '.png', out.getvalue()
            else:
                im.verify()
        data = data or f.read_bytes()
    except (OSError, ValueError, SyntaxError, NotImplementedError, Image.DecompressionBombError) as e:
        raise ProjectError(f'{f.name} is not a picture the app can read. Save it as PNG.') from e
    to, n = home / 'liveries' / key / (slug(f.stem, 60) + end), 2
    while to.exists() and to.resolve() != f.resolve() and to.read_bytes() != data:
        to = to.with_name(f'{slug(f.stem, 56)}_{n}{end}'); n += 1
    if to.resolve() != f.resolve():
        to.parent.mkdir(parents=True, exist_ok=True); to.write_bytes(data)
    return to.relative_to(home).as_posix()


def ini(rows):
    return '\n'.join(['[livery]'] + [f'{k} = {v}' for k, v in rows if v not in (None, '')]) + '\n'


def add_liveries(p):
    """Write the car's liveries into both packed mods. Gives what could not be placed."""
    label, mod, lost = p.doc['project']['label'], p.doc['project']['mod'], []
    names = template(p)
    for x in p.app['liveries']:
        folder = f'{label}_{x["key"]}'
        for game in ('gt3r', 'gt4r'):
            if not (p.dir / game / mod).is_dir():
                continue
            d = p.dir / game / mod / 'liveries' / folder
            d.mkdir(parents=True, exist_ok=True)
            for tex, f in x['pictures'].items():
                now = same(tex, names)
                if now is None:
                    if game == 'gt3r':
                        lost.append(f'{x["name"]}: the car no longer has the texture for {Path(f).name}. Choose its place again.')
                    continue
                picture(p.dir / f, names[now], d / now)
            (d / 'livery.ini').write_text(ini([('name', x['name']), ('author', x.get('author')), ('model', ('mod:' if game == 'gt3r' else '') + label),
                                              ('paint', x.get('paint', 0)), ('chip', x.get('chip') if game == 'gt4r' else None)]), encoding='utf-8', newline='\n')
    return lost


def set_dealer(file, rows):
    """Add keys to the [dealer] section of a packed car file."""
    text = file.read_text(encoding='utf-8')
    add = ''.join(f'{k} = {v}\n' for k, v in rows)
    text, n = re.subn(r'(?m)^\[dealer\][^\n]*\n', lambda m: m[0] + add, text, count=1)
    file.write_text(text if n else text.rstrip('\n') + '\n\n[dealer]\n' + add, encoding='utf-8', newline='\n')


def merge(src, to):
    for f in sorted(src.rglob('*')):
        n = f.relative_to(src)
        if not f.is_file() or str(n) in ('mod.ini', 'README.txt'):
            continue
        out = to / n
        if out.exists() and out.read_bytes() != f.read_bytes() and n.parts[0] not in ('makers', 'images'):
            raise ValueError(f'{n} is in both cars')
        if not out.exists():
            out.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, out)


def add_kits(p, kits):
    """Put the finished kits [(project, name)] into the main car's mods."""
    label, mod = p.doc['project']['label'], p.doc['project']['mod']
    for game in ('gt3r', 'gt4r'):
        main = p.dir / game / mod
        if not main.is_dir():
            continue
        thanks = []
        for kit, name in kits:
            k = kit.doc['project']
            for tail in ('', '_wheels'):
                src, to = kit.dir / game / (k['mod'] + tail), p.dir / game / (mod + tail)
                if not src.is_dir():
                    continue
                if not to.is_dir():
                    to.mkdir(parents=True)
                    (to / 'mod.ini').write_text((src / 'mod.ini').read_text(encoding='utf-8').replace(k['title'], p.doc['project']['title']), encoding='utf-8', newline='\n')
                merge(src, to)
            if game == 'gt4r':
                set_dealer(main / 'cars' / f'{k["label"]}.ini', [('kit_of', label), ('kit', name)])
            if (kit.dir / game / k['mod'] / 'README.txt').is_file():
                thanks.append(f'\n--- {name} ---\n' + (kit.dir / game / k['mod'] / 'README.txt').read_text(encoding='utf-8'))
        if thanks:
            f = main / 'README.txt'
            f.write_text((f.read_text(encoding='utf-8') if f.is_file() else '') + ''.join(thanks), encoding='utf-8', newline='\n')
        if game == 'gt4r' and p.app.get('stock_name'):
            set_dealer(main / 'cars' / f'{label}.ini', [('kit', p.app['stock_name'])])


def zip_again(p):
    for z in p.zips():
        top = p.dir / z.stem[-4:].lower()
        with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as f:
            for x in sorted(top.rglob('*')):
                if x.is_file():
                    f.write(x, x.relative_to(top).as_posix())


def built_key(p):
    """Changes when the project's mods must be made again."""
    h = hashlib.sha256((p.dir / 'car.toml').read_bytes())
    h.update(json.dumps([p.app['liveries'], p.app['sounds'], p.shape_key()], sort_keys=True).encode())
    for x in p.app['liveries']:
        for f in x['pictures'].values():
            if (p.dir / f).is_file():
                h.update((p.dir / f).read_bytes())
    return h.hexdigest()
