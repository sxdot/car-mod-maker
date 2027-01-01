"""A finished car mod, made with any tool, to change: its cars' figures, parts, paint, materials and lamps, and liveries.

The mod is unpacked into mod/ and changed there; a file is copied to before/ first, so every car can go back to how it came.
The liveries are kept beside it, and a new ZIP is made from both.
It needs neither Blender nor a disc: the textures come out of the mod's own .glb files (glbtex.py)."""
import copy
import json
import re
import shutil
import zipfile
from pathlib import Path

from . import glbtex, guess, inifile, looks, lamplines, tuning
from . import project as pj
from .project import MAX_UNZIPPED, ProjectError, one_line, slug

FILE = 'carmaker-mod.json'
GAMES = {'gt4r': 'GT4', 'gt3r': 'GT3'}
MODELS = ('file', 'menu', 'race', 'day', 'eve', 'night')
# what can be set in a car's file: its numbers with their limits, and its texts (None)
KEYS = {'car': dict(name=None, maker=None, year=(1880, 2100), price=(0, 99999999), category=None, donor=None, allow_wing=None, driver_side=None),
        'body': dict(weight_kg=(100, 20000), front_weight_pct=(10, 90), length_mm=(500, 12000), width_mm=(300, 4000), height_mm=(300, 4000), wheelbase_mm=(500, 8000),
                     front_track_mm=(200, 3500), rear_track_mm=(200, 3500), ride_height_mm=(10, 400), cd=(0.05, 3), frontal_area_m2=(0.1, 10), scale_suspension=None, scale_brakes=None),
        'powertrain': dict(power_ps=(1, 5000), torque_nm=(1, 9000), max_rpm=(1000, 25000), idle_rpm=(200, 5000), output_pct=(1, 255), sound_id=(1, 65535), layout=None,
                           aspiration=None, displacement=None),
        'drivetrain': dict(drive=None, front_torque_pct=(0, 100), gears=None, final_drive=(0.1, 20), reverse=(0.1, 20)),
        'tires': dict(front=None, rear=None, grip_pct=(10, 400)), 'model': dict(driver=None, lower_mm=(-1000, 1000), wheel=None),
        'dealer': dict(for_sale=None, list=None, description=None, kit_of=None, kit=None), 'reference': dict(top_speed_kmh=(10, 800)),
        'mod': dict(name=None, version=None, author=None, description=None)}
CHOICES = {'car.category': ('normal', 'racing', 'tuning', 'concept', 'production', 'race', 'rally'), 'drivetrain.drive': ('FF', 'FR', 'MR', 'RR', 'AWD'), 'dealer.list': ('new', 'legendary', 'both'),
           'car.driver_side': ('left', 'right'), **{k: ('yes', 'no') for k in ('car.allow_wing', 'body.scale_suspension', 'body.scale_brakes', 'model.driver', 'dealer.for_sale')}}
PICTURES = {'picture': (640, 448), 'thumb': (128, 84), 'logo': (256, 80)}
SAME, DOUBT = 0.6, 0.25     # how much of two cars' layouts must agree: surely the same texture, and perhaps


def read_ini(file):
    return inifile.read(file.read_bytes())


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
        self.current = None
        self.app = {'models': {}, 'stale': [], **self.app}
        self.again()
        if not self.cars:
            raise ProjectError('The mod in this project is gone. Import it again.')

    def again(self):
        self.cars = {c['label']: c for c in cars_in(self.dir / 'mod')}
        if self.current not in self.cars:
            busy = {x['car'] for x in self.app['liveries']}
            self.current = next((k for k in self.cars if k in busy), None) or next((k for k, c in self.cars.items() if not c['problem']), None) or next(iter(self.cars), None)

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
            note = f'{foreign} parts use a JPEG or a picture outside the model. The games show those as white, and a livery cannot cover them. Convert them to PNG in Materials.' if foreign else ''
            found[label] = dict(problem='' if files else 'Its model has no textures to paint on.', note=note, files=files)
        self.app['textures'] = found
        self.app['stale'] = []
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
            if q.get('show') in self.cars:
                self.current = q['show']
            if 'edit' in q:
                self.edit(q['edit'])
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

    # ------------------------------------------------------------------ changing the cars
    def keep(self, f):
        """Copy a file of the mod to before/ ahead of its first change."""
        to = self.dir / 'before' / f.relative_to(self.dir / 'mod')
        if f.is_file() and not to.exists():
            to.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, to)
        return to

    def changed(self):
        b = self.dir / 'before'
        return sorted(f.relative_to(b).as_posix() for f in b.rglob('*') if f.is_file() and (self.dir / 'mod' / f.relative_to(b)).is_file()
                      and f.read_bytes() != (self.dir / 'mod' / f.relative_to(b)).read_bytes()) if b.is_dir() else []

    def write(self, f, changes, exact=None):
        """Change a file of the mod: changes {section: {key: value or None}}, exact {section: [(key, value)]}."""
        text = old = inifile.decode(f.read_bytes())
        for name, kv in changes.items():
            text = inifile.put(text, name, kv)
        for name, rows in (exact or {}).items():
            text = inifile.whole(text, name, rows)
        if text != old:
            self.keep(f)
            tmp = f.with_name(f.name + '.new')
            tmp.write_text(text, encoding='utf-8', newline=''); tmp.replace(f)

    def mod_ini(self):
        root = self.cars[self.current]['root']
        return next((f for f in root.iterdir() if f.name.lower() == 'mod.ini'), None)

    def about(self):
        f = self.mod_ini()
        return read_ini(f).get('mod', {}) if f else {}

    @staticmethod
    def checked(path, v):
        """A value for a car's file as text, or None to take it out."""
        section, _, key = path.partition('.')
        if key not in KEYS.get(section, {}):
            raise ProjectError(f'{path} cannot be changed here.')
        v = one_line(v) if isinstance(v, str) else v
        if v in ('', None):
            return None
        if path in CHOICES:
            if v not in CHOICES[path]:
                raise ProjectError(f'{key} cannot be {v}.')
            return v
        if KEYS[section][key]:
            lo, hi = KEYS[section][key]
            try:
                n = float(v)
            except (TypeError, ValueError):
                n = float('nan')
            if not lo <= n <= hi:
                raise ProjectError(f'{key.replace("_", " ")} must be a number from {lo} to {hi}.')
            return f'{n:.6g}' if n < 1e5 else str(int(n))
        v = str(v)
        if path in ('tires.front', 'tires.rear'):
            return tuning.tyre(v)
        if path == 'drivetrain.gears':
            try:
                g = [float(x) for x in re.split(r'[\s,]+', v)]
            except ValueError:
                g = []
            if not 1 <= len(g) <= 11 or not all(0.05 < x < 30 for x in g):
                raise ProjectError('Write the gear ratios like this: 3.46 2.12 1.44 1.13 0.91')
            return ' '.join(f'{x:g}' for x in g)
        if path in ('car.donor', 'model.wheel', 'dealer.kit_of') and not re.fullmatch(r'[a-zA-Z0-9_:]{1,64}', v):
            raise ProjectError('A label has only letters, digits and _.')
        if re.search(r'\s#', v):
            raise ProjectError('The games take " #" for the start of a comment. Write the number without #.')
        return v[:200]

    def edit(self, q):
        car = self.cars[self.current]
        f, doc = car['ini'], read_ini(car['ini'])
        changes, exact, about = {}, {}, {}
        for path, v in (q.get('set') or {}).items():
            path = re.sub(r'^gt[34]r\.', '', path)
            if path in ('engine.curve', 'engine.redline_rpm'):
                if path.endswith('curve') and v:
                    from . import curves
                    got = curves.look({}, {'text': str(v)})
                    changes.setdefault('powertrain', {}).update(curve=got['text'], **{k: None for k in ('power_kw', 'power_hp', 'power_ps', 'torque_nm', 'torque_lbft')})
                else:
                    changes.setdefault('powertrain', {})['curve' if path.endswith('curve') else 'max_rpm'] = None if v in ('', None) else self.checked('powertrain.max_rpm', v)
                continue
            section, _, key = path.partition('.')
            new = self.checked(path, v)
            if section == 'mod':
                about[key] = new
                continue
            if path in ('car.name', 'car.donor') and new is None:
                raise ProjectError('The car needs a name and a donor.')
            to = changes.setdefault(section, {})
            to[key] = new
            same = {'power_ps': ('power_kw', 'power_hp'), 'torque_nm': ('torque_lbft',)}.get(key, ()) if section == 'powertrain' else ()
            to.update({k: None for k in same})
            if section == 'tires' and 'size' in doc.get('tires', {}):       # one size for both: write it out for each
                size = doc['tires']['size']
                to.update(size=None); to.setdefault('front', doc['tires'].get('front', size)); to.setdefault('rear', doc['tires'].get('rear', size))
        if 'paints' in q:
            rows = [(one_line(x.get('name') or '').replace('=', '-') or f'Colour {i + 1}', x['color']) for i, x in enumerate(q['paints']) if re.fullmatch(r'#[0-9a-fA-F]{6}', x.get('color') or '')]
            if not 1 <= len(rows) <= 64 or len({n for n, _ in rows}) < len(rows):
                raise ProjectError('A car has 1 to 64 paints, each with its own name.')
            if any(n[0] in '#[' for n, _ in rows):
                raise ProjectError('A paint\'s name cannot begin with # or [.')
            exact['paints'] = rows
            self.app['stale'] = [*{*self.app['stale'], self.current}]
        if 'smoke' in q:
            exact['exhaust_smoke'] = list(pj.clean_smoke(q['smoke']).items()) if q['smoke'] is not None else []
        if 'tuning' in q:
            if self.app['game'] != 'gt4r':
                raise ProjectError('Only GT4 R-Spec has settings for parts and suspension.')
            for name, kv in tuning.sections(q['tuning'], lambda n: doc.get(n.lower(), {})).items():
                exact[name] = list(kv.items())
        if 'exhausts' in q:
            changes.setdefault('model', {})['exhaust'] = pj.exhausts_to_text(q['exhausts']) or None
        if 'lamps' in q:
            new = lamplines.write(pj.lamps_to_toml([pj.clean_lamp(x) for x in q['lamps']]))
            changes['lamps'] = {k: new.get(k) for k in ('head', 'tail', 'brake')}
        if q.get('picture'):
            self._picture(q['picture'], car, changes)
        if 'materials' in q:
            for name, pick in q['materials'].items():
                if pick is not None and (pick.get('role') not in guess.ROLES or pick.get('color') and not re.fullmatch(r'#[0-9a-fA-F]{6}', pick['color'])):
                    raise ProjectError('That is not a material the games know.')
            for m in car['models']:
                rows = self.app['models'].setdefault(self._rel(m), {}).setdefault('materials', {})
                for name, pick in q['materials'].items():
                    rows.pop(name, None)
                    if pick is not None:
                        rows[name] = {k: pick[k] for k in ('role', 'alpha', 'color') if pick.get(k) not in (None, '')}
            self.make_models(car)
            self.app['stale'] = [*{*self.app['stale'], self.current}]
        if changes or exact:
            self.write(f, changes, exact)
        if about:
            m = self.mod_ini()
            if not m:
                raise ProjectError('This mod has no mod.ini.')
            self.write(m, {'mod': about})
        if q.get('undo'):
            self.undo()
        self.again()

    def _picture(self, q, car, changes):
        from PIL import Image
        kind = q.get('kind')
        if kind not in PICTURES:
            raise ProjectError('Unknown picture.')
        src, size = Path(str(q.get('file') or '')).expanduser(), PICTURES[kind]
        if kind == 'thumb' and self.app['game'] == 'gt3r':
            size = (51, 27)
        try:
            with Image.open(src) as im:
                im = im.convert('RGBA')
                k = max(size[0] / im.width, size[1] / im.height) if kind != 'logo' else min(size[0] / im.width, size[1] / im.height)
                im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
                out = Image.new('RGBA', size, (0, 0, 0, 0))
                out.paste(im, ((size[0] - im.width) // 2, (size[1] - im.height) // 2))
        except (OSError, ValueError, SyntaxError, NotImplementedError, Image.DecompressionBombError) as e:
            raise ProjectError(f'{src.name or "This"} is not a picture the app can read.') from e
        n, name = 1, f'images/{car["label"]}_{kind}_new.png'
        while (car['root'] / name).exists():
            n += 1; name = f'images/{car["label"]}_{kind}_new{n}.png'
        (car['root'] / name).parent.mkdir(exist_ok=True)
        out.save(car['root'] / name)
        changes.setdefault('dealer', {})[kind] = name

    def _rel(self, f):
        return f.relative_to(self.dir / 'mod').as_posix()

    def make_models(self, car):
        """Make the car's models anew from how they came, with all that was chosen for them."""
        for m in car['models']:
            plan = self.app['models'].get(self._rel(m), {})
            old = self.keep(m)
            try:
                new = glbtex.remake(old.read_bytes(), m.parent, bool(plan.get('png')), plan.get('materials'), guess.ROLES) if any(plan.values()) else old.read_bytes()
            except glbtex.GlbError as e:
                raise ProjectError(f'The model of {car["short"]} cannot be changed: {e}.') from e
            if new != m.read_bytes():
                tmp = m.with_name(m.name + '.new')
                tmp.write_bytes(new); tmp.replace(m)

    def to_png(self, tell=lambda text: None, stopped=lambda: False):
        """Turn the JPEG and other unreadable pictures of every car into PNGs inside its models, and its dealer pictures too."""
        for car in self.cars.values():
            if stopped():
                raise ProjectError('Stopped.')
            tell(car['short'])
            if any(glbtex.unread(m) for m in car['models']):
                for m in car['models']:
                    self.app['models'].setdefault(self._rel(m), {})['png'] = True
                self.make_models(car)
            changes = {}
            for kind, name in read_ini(car['ini']).get('dealer', {}).items():
                f = inside(car['root'], name) if kind in PICTURES else None
                if f and not glbtex.readable(f.read_bytes()):
                    to = f.with_name(f.stem + '_png.png')
                    to.write_bytes(glbtex._png(f.read_bytes()))
                    changes[kind] = to.relative_to(car['root']).as_posix()
            if changes:
                self.write(car['ini'], {'dealer': changes})
        self.again()
        self.read(tell, stopped)

    def undo(self):
        """Bring the current car back to how it came."""
        car = self.cars[self.current]
        for f in [car['ini'], *car['models']]:
            old = self.dir / 'before' / f.relative_to(self.dir / 'mod')
            if old.is_file():
                shutil.copy2(old, f)
            self.app['models'].pop(self._rel(f), None)
        self.app['stale'] = [*{*self.app['stale'], self.current}]

    def edit_view(self):
        """The current car in the form the app's own steps take a project in."""
        car = self.cars[self.current]
        ini = read_ini(car['ini'])

        def number(v):
            try:
                n = float(v)
                return int(n) if n == int(n) else n
            except (ValueError, OverflowError):
                return v
        doc = {s: {k: number(v) for k, v in ini.get(s, {}).items()} for s in ('car', 'body', 'powertrain', 'drivetrain', 'tires', 'model', 'dealer', 'reference')}
        pt, tires = doc['powertrain'], doc['tires']
        for k in ('name', 'maker', 'donor'):
            if k in doc['car']:
                doc['car'][k] = ini['car'][k]
        for key, other, k in (('power_ps', 'power_kw', 1 / 0.73549875), ('power_ps', 'power_hp', 0.7457 / 0.73549875), ('torque_nm', 'torque_lbft', 1.3558)):
            if key not in pt and isinstance(pt.get(other), (int, float)):
                pt[key] = round(pt[other] * k, 1)
        if 'size' in tires:
            tires.setdefault('front', tires['size']); tires.setdefault('rear', tires['size'])
        doc['drivetrain']['gears'] = ini.get('drivetrain', {}).get('gears', '')
        doc.update(paints=ini.get('paints', {}), project=dict(title=car['short']), source=dict(front='-y', up='z'), maker={}, credits={},
                   engine={k: v for k, v in (('curve', ini.get('powertrain', {}).get('curve')), ('redline_rpm', pt.get('max_rpm'))) if v}, gt4r={})
        smoke = ini.get('exhaust_smoke')
        if smoke is not None:
            doc['gt4r']['exhaust_smoke'] = {k: v if k in ('color', 'rpm') else number(v) for k, v in smoke.items()}
        out = dict(dir=str(self.dir) + '/' + self.current, imported=True, doc=doc, parts=[], materials=[], new_layouts=[], todo={}, hubs=None, zips=[], converted=None, unread=0,
                   app=dict(made_here=False, parts={}, only_part={}, materials={}, axles=None, wheel=None, splits={}, sound_like={}),
                   lamps=pj.lamps_from_toml(lamplines.read(ini.get('lamps', {}))), exhausts=pj.exhausts_from_text(ini.get('model', {}).get('exhaust', '')),
                   tuning=tuning.view(lambda n: ini.get(n.lower(), {})), pictures={k: bool(inside(car['root'], ini.get('dealer', {}).get(k, ''))) for k in PICTURES})
        if car['models']:
            try:
                out.update(self._shape(car, doc))
            except (glbtex.GlbError, OSError, KeyError, TypeError, ValueError, IndexError, AttributeError) as e:
                out['trouble'] = f'Its 3D model cannot be shown: {e}.'
        return out

    def _shape(self, car, doc):
        main = car['models'][0]
        old = self.original(main)
        d = glbtex.head(old)
        picks = self.app['models'].get(self._rel(main), {}).get('materials', {})
        names = [str(m.get('name') or '') for m in d.get('materials', [])]
        parts, count, lo, hi = {}, {}, [1e9] * 3, [-1e9] * 3
        for n in d.get('nodes', []):
            if 'mesh' not in n:
                continue
            x = parts.setdefault(str(n.get('name') or ''), dict(name=str(n.get('name') or ''), role='body', faces=0, mats=[]))
            for p in d['meshes'][n['mesh']].get('primitives', []):
                name = names[p['material']] if 'material' in p else ''
                a = d['accessors'][p['indices'] if 'indices' in p else p['attributes']['POSITION']]
                x['faces'] += a['count'] // 3; count[name] = count.get(name, 0) + a['count'] // 3
                if name not in x['mats']:
                    x['mats'].append(name)
                at = d['accessors'][p['attributes']['POSITION']]
                if 'min' in at and not any(k in n for k in ('matrix', 'rotation', 'scale', 'translation')):
                    lo = [min(a, b) for a, b in zip(lo, at['min'])]; hi = [max(a, b) for a, b in zip(hi, at['max'])]
        rows = []
        for i, m in enumerate(d.get('materials', [])):
            name = names[i]
            if name not in count or any(r['name'] == name for r in rows):
                continue
            pbr = m.get('pbrMetallicRoughness', {})
            row = dict(name=name, parts=[p['name'] for p in parts.values() if name in p['mats']], faces=count[name], textured='baseColorTexture' in pbr, base=pbr.get('baseColorFactor'),
                       role=pj.role_of(name), by='the mod')
            if name in picks:
                row.update(picks[name], by='you')
            rows.append(row)
        body, n = doc['body'], lambda v, d: v if isinstance(v, (int, float)) and v > 0 else d
        wb = n(body.get('wheelbase_mm'), max(1500, (hi[2] - lo[2]) * 580) if hi[2] > lo[2] else 2600) / 1000
        hubs, radius, wide = {}, {}, {}
        for axle, z in (('f', wb / 2), ('r', -wb / 2)):
            t = re.match(r'(\d+)\s*/\s*(\d+)\s*Z?R\s*([\d.]+)', str(doc['tires'].get({'f': 'front', 'r': 'rear'}[axle], '')), re.I)
            r, w = (float(t[3]) * 0.0127 + int(t[1]) * int(t[2]) / 1e5, int(t[1]) / 1000) if t else (0.32, 0.22)
            track = n(body.get({'f': 'front_track_mm', 'r': 'rear_track_mm'}[axle]), 1500) / 1000
            for side, x in (('l', track / 2), ('r', -track / 2)):
                hubs[axle + side], radius[axle + side], wide[axle + side] = [x, r, z], r, w
        return dict(parts=list(parts.values()), materials=sorted(rows, key=lambda r: -r['faces']), unread=sum(glbtex.unread(m) for m in car['models'][:1]),
                    converted=dict(fresh=True, hubs_gltf=hubs, tyre_radius_m=radius, tyre_width_m=wide, scale=1, problems=[], materials=[main.stat().st_mtime]))

    def original(self, f):
        old = self.dir / 'before' / f.relative_to(self.dir / 'mod')
        return old if old.is_file() else f

    def file(self, what):
        """A file of the current car for the page: view (the model as it came), body (as it is now) or a dealer picture."""
        car = self.cars[self.current]
        if what in ('view', 'body') and car['models']:
            return self.original(car['models'][0]) if what == 'view' else car['models'][0]
        if what in PICTURES:
            return inside(car['root'], read_ini(car['ini']).get('dealer', {}).get(what, ''))
        return None

    # ------------------------------------------------------------------ the new mod
    def todo(self):
        out = [f'{x["name"]}: choose at least one picture, or remove this livery.' for x in self.app['liveries'] if not x['pictures']]
        for x in self.app['liveries']:
            if any(not self.texture(x['car'], t) for t in x['pictures']):
                out.append(f'{x["name"]}: the textures of its car have changed. Read them again in Liveries, and choose its pictures again.')
        return out if self.app['liveries'] or self.app['left_out'] or self.changed() else ['Change something first, or add a livery.']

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
        return dict(edit=self.edit_view(), current=self.current, stale=bool(self.app['stale']), changed=self.changed(), mod=self.about(), dir=str(self.dir), title=self.app['title'], game=self.app['game'], cars=cars, liveries=self.app['liveries'], left_out=self.app['left_out'], todo=self.todo(),
                    read=bool(self.app['textures']), zip=dict(name=out.name, size=out.stat().st_size, fresh=out.stat().st_mtime >= at) if out.is_file() else None)
