"""A finished car mod, made with any tool, that gets liveries added.

The mod is unpacked into mod/ and never changed there. The liveries are kept beside it, and a new ZIP is made from both.
It needs neither Blender nor a disc: the textures come out of the mod's own .glb files (glbtex.py)."""
import copy
import json
import re
import shutil
import zipfile
from pathlib import Path

from . import glbtex, looks
from .project import MAX_UNZIPPED, ProjectError, one_line, slug

FILE = 'carmaker-mod.json'
GAMES = {'gt4r': 'GT4', 'gt3r': 'GT3'}
MODELS = ('file', 'menu', 'race', 'day', 'eve', 'night')
SAME, DOUBT = 0.6, 0.25     # how much of two cars' layouts must agree: surely the same texture, and perhaps


def read_ini(file):
    """{section: {key: value}} in the way the games read it: small letters, ';' begins a comment, sections may come twice."""
    out, at = {}, {}
    for line in file.read_bytes().decode('utf-8-sig', 'replace').splitlines():
        line = line.split(';', 1)[0].strip()
        if line.startswith('[') and ']' in line:
            at = out.setdefault(line[1:line.index(']')].strip().lower(), {})
        elif '=' in line and not line.startswith('#'):
            k, v = line.split('=', 1)
            at[k.strip() if at is out.get('paints') else k.strip().lower()] = v.strip()
    return out


def inside(root, name):
    """A file of the mod by the name its .ini gives, or None. Windows does not mind capitals, so neither does this."""
    at = root
    for part in Path(name.replace('\\', '/')).parts:
        if part in ('..', '/') or ':' in part:
            return None
        there = at / part
        if not there.exists() and at.is_dir():
            there = next((f for f in at.iterdir() if f.name.lower() == part.lower()), there)
        at = there
    return at if at.is_file() else None


def cars_in(folder):
    """[{label, name, ini, root, models, paint, problem}] of every mod car below a folder."""
    out = []
    for f in sorted(folder.rglob('*')):
        if f.suffix.lower() != '.ini' or f.parent.name.lower() != 'cars' or '__MACOSX' in f.parts or f.name.startswith('.') or not f.is_file():
            continue
        doc = read_ini(f)
        car, model, root = doc.get('car', {}), doc.get('model', {}), f.parent.parent
        label = (car.get('label') or f.stem).lower()
        if not re.fullmatch(r'[a-z0-9_]{1,64}', label):
            continue
        names = list(dict.fromkeys(model[k] for k in MODELS if model.get(k)))
        files = [inside(root, n) for n in names]
        colours = [c for c in doc.get('paints', {}).values() if re.match(r'#[0-9a-fA-F]{6}', c)]
        problem = ('It borrows the body of a car on the disc, so there are no textures here to paint.' if not names
                   else 'Its model is missing: ' + ', '.join(n for n, x in zip(names, files) if not x) if None in files else '')
        out.append(dict(label=label, name=' '.join(x for x in (car.get('maker'), car.get('name') or label) if x), short=car.get('name') or label, ini=f, root=root,
                        models=[x for x in files if x], paint=colours[0][:7] if colours else None, category=car.get('category', '').lower(), problem=problem))
    twice = {c['label'] for c in out if sum(x['label'] == c['label'] for x in out) > 1}
    if twice:
        raise ProjectError(f'The car {sorted(twice)[0]} is in there twice. Choose the ZIP for one game only.')
    return out


def unpack(src, to):
    """Unpack a mod's ZIP, or copy its folder, into the folder `to`."""
    src = Path(src).expanduser()
    if src.is_dir():
        if not any(d.is_dir() and d.name.lower() == 'cars' for x in (src, *(d for d in src.iterdir() if d.is_dir())) for d in x.iterdir() if d.is_dir()):
            raise ProjectError('This folder is not a car mod: it has no "cars" folder.')
        if to.resolve().is_relative_to(src.resolve()):
            raise ProjectError('Choose the folder of the mod itself.')
        if sum(f.stat().st_size for f in src.rglob('*') if f.is_file()) > MAX_UNZIPPED:
            raise ProjectError('This folder is larger than 4 GB. Choose the folder of one mod.')
        shutil.copytree(src, to / src.name)
        return
    if not src.is_file():
        raise ProjectError(f'{src} was not found.')
    if src.suffix.lower() != '.zip':
        raise ProjectError('Choose the mod\'s .zip, or unpack it and choose its folder.')
    try:
        with zipfile.ZipFile(src) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:
                raise ProjectError('This ZIP is larger than 4 GB unpacked.')
            z.extractall(to)        # Python drops absolute paths and ".." itself
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError) as e:
        raise ProjectError(f'This ZIP could not be opened: {e}') from e


def textures_of(car, stopped=lambda: False):
    """(the car's textures as glbtex gives them, one per key over all its models; how many pictures the games cannot read)."""
    import numpy as np
    seen, foreign = {}, 0
    for data in dict.fromkeys(f.read_bytes() for f in car['models']):
        if stopped():
            raise ProjectError('Stopped.')
        try:
            rows, bad = glbtex.textures(data, car['paint'])
        except glbtex.GlbError as e:
            raise ProjectError(f'The model of {car["short"]} cannot be used: {e}.') from e
        foreign = max(foreign, bad)
        for t in rows:
            if t['key'] in seen:
                seen[t['key']]['spots'] = np.union1d(seen[t['key']]['spots'], t['spots'])
            else:
                seen[t['key']] = t
    return list(seen.values()), foreign


def alike(a, b):
    """How much two layouts agree, 0 to 1."""
    import numpy as np
    both = len(np.intersect1d(a, b, assume_unique=True))
    return both / max(1, len(a) + len(b) - both)


def plain(name):
    return re.sub(r'([-_. ]\d{1,3})+$', '', re.sub(r'\.(png|dds|tga|jpe?g)\b', '', name.lower()))


def pair(mine, theirs):
    """[(my texture, theirs, sure)] for those that lie on both cars alike but look different, and how many of theirs that are
    drawn on have no place here."""
    left = [t for t in theirs if not t['blank']]
    here = {t['key'] for t in mine}
    left, free = [t for t in left if t['key'] not in here], [t for t in mine if t['key'] not in {x['key'] for x in left}]
    rows = []
    for i, a in enumerate(free):
        for j, b in enumerate(left):
            s, named = alike(a['spots'], b['spots']), plain(a['name']) == plain(b['name']) and not a['blank']
            if s >= DOUBT or named:
                rows.append((s + 0.2 * named, s, named, i, j))
    out, used, given = [], set(), set()
    for _, s, named, i, j in sorted(rows, reverse=True):
        if i not in used and j not in given:
            used.add(i); given.add(j)
            out.append((free[i], left[j], s >= SAME))
    return out, len(left) - len(given)


class Finished:
    """The open mod. It has the few things of a Project that a Job needs: dir."""
    def __init__(self, folder):
        self.dir = Path(folder).expanduser().resolve()
        try:
            self.app = json.loads((self.dir / FILE).read_text(encoding='utf-8'))
        except (OSError, ValueError) as e:
            raise ProjectError(f'{self.dir} is not an imported mod, or its {FILE} is damaged.') from e
        self.cars = {c['label']: c for c in cars_in(self.dir / 'mod')}
        if not self.cars:
            raise ProjectError('The mod in this project is gone. Import it again.')

    @classmethod
    def create(cls, projects, source):
        src = Path(str(source)).expanduser()
        if not str(source).strip():
            raise ProjectError('Choose the mod first.')
        stem = src.name if src.is_dir() else src.stem
        base = re.sub(r'[^A-Za-z0-9._-]+', '-', stem).strip('-.') or 'Mod'
        folder, n = Path(projects).expanduser() / f'{base}-liveries', 2
        while folder.exists():
            folder = folder.with_name(f'{base}-liveries-{n}'); n += 1
        try:
            (folder / 'mod').mkdir(parents=True)
            unpack(src, folder / 'mod')
            cars = cars_in(folder / 'mod')
            if not cars:
                raise ProjectError('There is no car in this mod. It needs a "cars" folder with an .ini file.')
            if all(c['problem'] for c in cars):
                raise ProjectError(f'{cars[0]["short"]}: {cars[0]["problem"]}')
            app = dict(title=stem, zip=f'{stem}.zip', game=cls.guess(stem, cars), liveries=[], left_out=[], textures={})
            (folder / FILE).write_text(json.dumps(app, indent=1, ensure_ascii=False), encoding='utf-8')
            return cls(folder)
        except Exception:
            shutil.rmtree(folder, ignore_errors=True)
            raise

    @staticmethod
    def guess(stem, cars):
        """Which game the mod is for: its name says so, or the words the two games have for a kind of car."""
        named = re.search(r'gt3r|gt4r', stem.lower()) or next((m for c in cars if (m := re.search(r'gt3r|gt4r', c['root'].name.lower()))), None)
        if named:
            return named[0]
        return 'gt3r' if any(c['category'] in ('production', 'race', 'rally') for c in cars) else 'gt4r'

    def save(self):
        tmp = self.dir / (FILE + '.new')
        tmp.write_text(json.dumps(self.app, indent=1, ensure_ascii=False), encoding='utf-8')
        tmp.replace(self.dir / FILE)

    # ------------------------------------------------------------------ textures
    def read(self, tell=lambda text: None, stopped=lambda: False):
        """Take the textures of every car out of its model, as pictures to paint on. One bad car does not stop the others."""
        from PIL import Image
        found = {}
        for label, car in self.cars.items():
            if car['problem']:
                continue
            tell(car['short'])
            d = self.dir / 'work/textures' / label
            shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
            try:
                rows, foreign = textures_of(car, stopped)
            except ProjectError as e:
                if stopped():
                    raise
                found[label] = dict(problem=str(e), files=[])
                continue
            any_paint, files = any(t['paint'] for t in rows), []
            for t in rows:
                body = t['paint'] or not any_paint
                name = glbtex.file_name(t, body)
                im = Image.fromarray(t['pixels'])
                (im.resize((glbtex.BLANK,) * 2) if t['blank'] else im).save(d / name)
                files.append(dict(file=name, name=re.sub(r'-\d+$', '', t['name']) or 'texture', paint=body))
            files.sort(key=lambda t: (not t['paint'], t['name'].lower()))
            note = f'{foreign} parts use a JPEG or a picture outside the model. The games show those as white, and a livery cannot cover them.' if foreign else ''
            found[label] = dict(problem='' if files else 'Its model has no textures to paint on.', note=note, files=files)
        self.app['textures'] = found
        self.save()

    def texture(self, label, name):
        known = {t['file'] for t in self.app['textures'].get(label, {}).get('files', [])}
        f = self.dir / 'work/textures' / label / name
        return f if name in known and f.is_file() else None

    def taken_picture(self, key, name):
        x = next((x for x in self.app['liveries'] if x['key'] == key), None)
        f = self.dir / x['pictures'][name] if x and name in x['pictures'] else None
        return f if f and f.is_file() else None

    # ------------------------------------------------------------------ liveries
    def own_liveries(self, label):
        """The liveries that the mod already had."""
        out = []
        for f in sorted((self.dir / 'mod').rglob('livery.ini')):
            x = read_ini(f).get('livery', {})
            if x.get('model', '').lower().removeprefix('mod:') == label:
                out.append(x.get('name') or f.parent.name)
        return out

    def add(self, label, name, author=''):
        if label not in self.cars:
            raise ProjectError('This car is not in the mod.')
        name = one_line(name or '').replace('=', '-')[:40].strip()
        if not name:
            raise ProjectError('Give the livery a name first.')
        taken = {x['key'] for x in self.app['liveries']} | {f.parent.name.lower().removeprefix(label + '_') for f in (self.dir / 'mod').rglob('livery.ini')}
        key, n = slug(name, 24), 2
        while key in taken:
            key = f'{slug(name, 20)}_{n}'; n += 1
        x = dict(key=key, car=label, name=name, author=one_line(author or '')[:80], chip='', pictures={}, doubt=[], note='')
        self.app['liveries'].append(x)
        return x

    def change(self, q, author=''):
        old = copy.deepcopy(self.app)
        try:
            if q.get('game') in GAMES:
                self.app['game'] = q['game']
            if q.get('add'):
                self.add(q.get('car'), q['add'], author)
            if 'left_out' in q:
                out = [c for c in dict.fromkeys(q['left_out']) if c in self.cars]
                if len(out) == len(self.cars):
                    raise ProjectError('At least one car must stay in the mod.')
                busy = next((self.cars[x['car']]['short'] for x in self.app['liveries'] if x['car'] in out), None)
                if busy:
                    raise ProjectError(f'{busy} has liveries here, so it must stay in the mod.')
                self.app['left_out'] = out
            if q.get('livery'):
                x = next((x for x in self.app['liveries'] if x['key'] == q['livery']), None)
                if x is None:
                    raise ProjectError('This livery is gone.')
                if q.get('remove'):
                    self.app['liveries'].remove(x)
                if one_line(q.get('name') or ''):
                    x['name'] = one_line(q['name']).replace('=', '-')[:40]      # its folder keeps its name: saves know the livery by it
                if 'author' in q:
                    x['author'] = one_line(q['author'] or '')[:80]
                if 'chip' in q:
                    x['chip'] = ', '.join(re.findall(r'#[0-9a-fA-F]{6}', q['chip'] or '')[:4])
                for tex, f in (q.get('pictures') or {}).items():
                    if not self.texture(x['car'], tex):
                        raise ProjectError('The car has no such texture.')
                    x['pictures'].pop(tex, None)
                    x['doubt'] = [t for t in x['doubt'] if t != tex]
                    if f:
                        x['pictures'][tex] = looks.bring_picture(self.dir, f, x['key'])
        except Exception:
            self.app = old
            raise
        self.save()

    def others(self, path=None):
        """The cars that a livery can be taken from: those of another mod, or this mod's own."""
        if not path:
            return [dict(label=c['label'], name=c['short'], problem=c['problem']) for c in self.cars.values()]
        to = self.dir / 'work/from'
        shutil.rmtree(to, ignore_errors=True); to.mkdir(parents=True)
        unpack(path, to)
        cars = cars_in(to)
        if not cars:
            raise ProjectError('There is no car in this mod.')
        return [dict(label=c['label'], name=c['short'], problem=c['problem']) for c in cars]

    def take(self, label, labels, other, author='', tell=lambda text: None, stopped=lambda: False):
        """Make a livery for the car `label` out of each of the cars `labels`: the pictures of theirs that lie on the same places."""
        from PIL import Image
        import numpy as np
        there = {c['label']: c for c in cars_in(self.dir / 'work/from')} if other else self.cars
        if label not in self.cars or not self.app['textures'].get(label, {}).get('files'):
            raise ProjectError('This car has no textures to paint on.')
        old, said = copy.deepcopy(self.app), []
        try:
            mine, _ = textures_of(self.cars[label], stopped)
            names = {t['key']: next(f['file'] for f in self.app['textures'][label]['files'] if t['key'] in f['file']) for t in mine}
            for one in labels:
                car = there.get(one)
                if not car or car['problem']:
                    raise ProjectError(f'{car["short"] if car else one} cannot be used. {car["problem"] if car else ""}'.strip())
                tell(car['short'])
                theirs, _ = textures_of(car, stopped)
                pairs, lost = pair(mine, theirs)
                if not pairs:
                    said.append(f'{car["short"]}: no livery was made. ' + ('It looks the same as this car.' if {t['key'] for t in theirs} <= set(names) else
                                'Its textures are laid out differently, so they do not fit on this car.'))
                    continue
                x = self.add(label, car['short'], author)
                d = self.dir / 'liveries' / x['key']
                shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
                cut = False
                for t, new, sure in pairs:
                    f = d / f'{slug(new["name"], 40)}-{new["key"]}.png'
                    Image.fromarray(new['pixels']).save(f)
                    x['pictures'][names[t['key']]] = f.relative_to(self.dir).as_posix()
                    if not sure:
                        x['doubt'].append(names[t['key']])
                    size = (64, 64)
                    a, b = (np.asarray(Image.fromarray(np.ascontiguousarray(i['alpha'])).resize(size), 'i2') for i in (t, new))
                    cut |= not t['blank'] and float((b - a).max()) > 128 and float((b - a > 128).mean()) > 0.01
                notes = ([f'{lost} of its textures have no place on this car.'] if lost else []) + (
                    ['It has drawings where this car is see-through. Those stay invisible, because a livery cannot change what is see-through.'] if cut else [])
                x['note'] = ' '.join(notes)
        except Exception:
            self.app = old
            raise
        self.save()
        return said

    # ------------------------------------------------------------------ the new mod
    def todo(self):
        out = [f'{x["name"]}: choose at least one picture, or remove this livery.' for x in self.app['liveries'] if not x['pictures']]
        for x in self.app['liveries']:
            if any(not self.texture(x['car'], t) for t in x['pictures']):
                out.append(f'{x["name"]}: the textures of its car are not read yet. Read them again.')
        return out if self.app['liveries'] else ['Add a livery first.']

    def build(self):
        """The mod as it came, with the liveries in it, as a ZIP of the same name and layout: it then replaces the old one."""
        if self.todo():
            raise ProjectError(' '.join(self.todo()))
        new = self.dir / 'work/new'
        shutil.rmtree(new, ignore_errors=True)
        shutil.copytree(self.dir / 'mod', new, ignore=shutil.ignore_patterns('__MACOSX', '.DS_Store'))
        cars = {c['label']: c for c in cars_in(new)}
        for label in self.app['left_out']:
            car = cars.pop(label)
            car['ini'].unlink()
            for f in car['models']:
                if not any(f in c['models'] for c in cars.values()):
                    f.unlink(missing_ok=True)
            for f in list(new.rglob('livery.ini')):
                if read_ini(f).get('livery', {}).get('model', '').lower().removeprefix('mod:') == label:
                    shutil.rmtree(f.parent)
        gt4 = self.app['game'] == 'gt4r'
        for x in self.app['liveries']:
            root = cars[x['car']]['root']
            above = next((d for d in root.iterdir() if d.is_dir() and d.name.lower() == 'liveries'), root / 'liveries')
            d = above / f'{x["car"]}_{x["key"]}'
            d.mkdir(parents=True)
            for tex, f in x['pictures'].items():
                looks.picture(self.dir / f, self.texture(x['car'], tex), d / tex)
            (d / 'livery.ini').write_text(looks.ini([('name', x['name']), ('author', x['author']), ('model', ('' if gt4 else 'mod:') + x['car']), ('paint', 0),
                                                     ('chip', x['chip'] if gt4 else None)]), encoding='utf-8', newline='\n')
        out = self.dir / 'dist' / self.app['zip']
        out.parent.mkdir(exist_ok=True)
        tmp = out.with_name(out.name + '.new')
        with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as z:
            for f in sorted(new.rglob('*')):
                if f.is_file():
                    z.write(f, f.relative_to(new).as_posix())
        tmp.replace(out)
        shutil.rmtree(new, ignore_errors=True)
        return out

    def view(self):
        cars = []
        for label, c in self.cars.items():
            t = self.app['textures'].get(label, {})
            cars.append(dict(label=label, name=c['name'], problem=c['problem'] or t.get('problem', ''), note=t.get('note', ''), textures=t.get('files', []), own=self.own_liveries(label)))
        out = self.dir / 'dist' / self.app['zip']
        at = (self.dir / FILE).stat().st_mtime
        return dict(dir=str(self.dir), title=self.app['title'], game=self.app['game'], cars=cars, liveries=self.app['liveries'], left_out=self.app['left_out'], todo=self.todo(),
                    read=bool(self.app['textures']), zip=dict(name=out.name, size=out.stat().st_size, fresh=out.stat().st_mtime >= at) if out.is_file() else None)
