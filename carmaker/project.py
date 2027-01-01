"""A car project: car.toml (carkit's own file) plus carmaker.json (what was picked in the app).

The app owns the parts, the materials and the lamps picked in it and writes them into car.toml. Everything else that is
in car.toml, such as sections written by hand, is kept as it is."""
import copy
import hashlib
import json
import math
import re
import shutil
import tomllib
import unicodedata
import zipfile
from pathlib import Path

from . import looks
from . import sounds as snd
from . import guess, tomlw

MODELS = ('.glb', '.gltf', '.fbx', '.obj', '.dae', '.kn5', '.blend')
PICTURES = ('.png', '.jpg', '.jpeg', '.tga', '.dds', '.bmp', '.tif', '.tiff', '.webp')
MAX_UNZIPPED = 4 * 1024 ** 3
COUNTRIES = {   # name: (GT4 code, the GT3 region whose page the maker's dealer goes on)
    'Japan': ('JP', 'jp'), 'United States': ('US', 'us'), 'United Kingdom': ('GB', 'uk'), 'Germany': ('DE', 'gr'),
    'France': ('FR', 'fr'), 'Italy': ('IT', 'it'), 'Belgium': ('BE', 'bel'), 'Australia': ('AU', 'aus'),
    'South Korea': ('KR', 'jp'), 'Netherlands': ('NL', 'bel'), 'Sweden': ('SE', 'gr'), 'Spain': ('ES', 'fr')}
# makers with a dealer of their own on the discs; for any other the mod brings one
DEALERS = {
    'gt3r': 'acura|alfa romeo|aston martin|audi|bmw|chevrolet|citroen|daihatsu|dodge|fiat|ford|gillet|honda|jaguar|lancia|lister|lotus|'
            'mazda|mercedes-benz|mini|mitsubishi|nissan|opel|pagani|panoz|peugeot|renault|ruf|shelby|subaru|suzuki|tommy kaira|toyota|tvr|'
            'volkswagen'.split('|'),
    'gt4r': 'ac cars|acura|alfa romeo|alpine|amuse|asl|aston martin|audi|autobianchi|bentley|blitz|bmw|buick|cadillac|callaway|caterham|'
            'chaparral|chevrolet|chrysler|citroen|cizeta|daihatsu|dmc|dodge|dome|eagle|fiat|ford|fpv|gillet|ginetta|hks|holden|hommell|honda|'
            'hpa motorsports|hyundai|infiniti|isuzu|jaguar|jay leno|jensen|lancia|land rover|lexus|lister|lotus|marcos|mazda|mercedes-benz|'
            "mercury|mg|mine's|mini|mitsubishi|mugen|nike|nismo|nissan|opel|opera performance|pagani|panoz|pescarolo|peugeot|plymouth|pontiac|"
            "proto motors|re amemiya|renault|ruf|saleen|scion|seat|shelby|spoon|spyker|subaru|suzuki|tommy kaira|tom's|toyota|trd|trial|triumph|"
            'tvr|volkswagen|volvo'.split('|')}
KINDS = {'production': ('production', 'normal'), 'race': ('race', 'racing'), 'rally': ('rally', 'racing')}
ENGINE = ('power_ps', 'power_rpm', 'torque_nm', 'torque_rpm', 'redline_rpm')


STAND_INS = [f'carmaker tyre {k}' for k in ('fl', 'fr', 'rl', 'rr')]      # as own_wheels.py names them
OWN_RIM = 'carmaker rim'
PLACES = ('front', 'rear', 'side', 'mid', 'height', 'radius', 'width')
KN5 = Path(__file__).resolve().parent.parent / 'carkit' / 'blender'


class ProjectError(Exception):
    """A problem to show to the user as it is."""


def ascii_name(text):
    return unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode()


def slug(text, limit=40):
    return re.sub(r'[^a-z0-9]+', '_', ascii_name(text).lower()).strip('_')[:limit].strip('_') or 'car'


def one_line(text):
    """Text that is safe as one value of the games' .ini files: no line break, and no ';', which starts a comment."""
    return re.sub(r'\s+', ' ', str(text).replace(';', ',')).strip()


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def exactly(names):
    return '^(?:' + '|'.join(re.escape(n) for n in sorted(names)) + ')$' if names else ''


# ---------------------------------------------------------------------------------------------- bringing the model in
def _side_files(src):
    """The files a model needs beside it: named by the file where it says so, else the pictures around it."""
    base = src.parent
    names = []
    if src.suffix.lower() == '.gltf':
        doc = json.loads(src.read_text(encoding='utf-8'))
        from urllib.parse import unquote
        names = [unquote(x['uri']) for k in ('buffers', 'images') for x in doc.get(k, []) if x.get('uri') and not x['uri'].startswith('data:')]
    elif src.suffix.lower() == '.obj':
        with open(src, encoding='utf-8', errors='replace') as f:
            names = [line.split(None, 1)[1].strip() for line in f if line.startswith('mtllib ')]
        for n in list(names):
            if (base / n).is_file():
                names += [line.split()[-1] for line in (base / n).read_text(encoding='utf-8', errors='replace').splitlines()
                          if re.match(r'\s*(map_|bump|disp|norm)', line, re.I) and len(line.split()) > 1]
    out = {}
    for n in names:
        f = (base / n.replace('\\', '/')).resolve()
        if f.is_file() and f.is_relative_to(base.resolve()):
            out[f] = f.relative_to(base.resolve())
    if src.suffix.lower() in ('.fbx', '.dae', '.obj'):
        for d, to in ((base, Path()), (base / 'textures', Path('textures')), (base.parent / 'textures', Path('textures'))):
            if d.is_dir():
                out.update({f.resolve(): to / f.name for f in d.iterdir() if f.is_file() and f.suffix.lower() in PICTURES})
    return out


def _model_in(folder):
    found = [f for f in folder.rglob('*') if f.is_file() and f.suffix.lower() in MODELS and not f.name.startswith('.') and '__MACOSX' not in f.parts
             and not re.search(r'collider|_lod_?[b-z]\b', f.stem, re.I)]
    if not found:
        raise ProjectError('There is no 3D model in this ZIP that can be used (' + ', '.join(MODELS) + ').')
    order = {'.glb': 0, '.gltf': 0, '.kn5': 0, '.blend': 1, '.fbx': 2, '.dae': 3, '.obj': 3}
    return min(found, key=lambda f: (order[f.suffix.lower()], -f.stat().st_size))


def bring_in(src, refs):
    """Copy the model, or unpack its ZIP, into the project's references folder; returns the model's path there."""
    refs.mkdir(parents=True, exist_ok=True)
    if src.suffix.lower() == '.zip':
        to = refs / slug(src.stem)
        try:
            with zipfile.ZipFile(src) as z:
                if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:
                    raise ProjectError('This ZIP is larger than 4 GB unpacked. Unpack it yourself and choose the model file.')
                z.extractall(to)     # Python drops absolute paths and ".." itself
        except (zipfile.BadZipFile, NotImplementedError, RuntimeError) as e:
            raise ProjectError(f'This ZIP could not be opened: {e}') from e
        inner = [f for f in to.rglob('*.zip')]
        try:
            return _model_in(to)
        except ProjectError:
            if len(inner) == 1:      # Sketchfab packs the author's own ZIP inside its own
                return bring_in(inner[0], to)
            raise
    if src.suffix.lower() not in MODELS:
        raise ProjectError(f'{src.suffix or "This file"} is not supported. Use one of: ' + ', '.join(MODELS) + ' or a .zip.')
    dst = refs / src.name
    if src.resolve() != dst.resolve():
        try:
            side = _side_files(src)
        except (OSError, ValueError) as e:
            raise ProjectError(f'{src.name} could not be read: {e}') from e
        shutil.copy2(src, dst)
        for f, rel in side.items():
            (refs / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, refs / rel)
    return dst


def _made_by(file):
    """The author and licence that Sketchfab writes into a glTF file."""
    try:
        d = file.read_bytes()
        j = json.loads(d[20:20 + int.from_bytes(d[12:16], 'little')] if d[:4] == b'glTF' else d)
        x = j['asset']['extras']
        name, licence = (re.sub(r'\s*\(http.*', '', str(x.get(k) or '')) for k in ('author', 'license'))
        return one_line(name + (f' ({licence})' if name and licence else ''))[:200]
    except (OSError, ValueError, LookupError, TypeError, AttributeError):
        return ''


# ---------------------------------------------------------------------------------------------- the project
class Project:
    def __init__(self, folder):
        self.dir = Path(folder).expanduser().resolve()
        if not (self.dir / 'car.toml').is_file():
            raise ProjectError(f'{self.dir} is not a car project: it has no car.toml.')
        try:
            text = (self.dir / 'car.toml').read_text(encoding='utf-8')
            self.doc = tomllib.loads(text)
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
            raise ProjectError(f'car.toml has a mistake in it: {e}') from e
        self.app = {'made_here': False, 'parts': {}, 'parts_changed': False, 'materials': {}, 'only_part': {}, 'lamps': None,
                    'base_materials': self.doc.get('materials', []), 'credits': None, 'kind': None, 'dealer': 'auto', 'curve_here': False,
                    'converted_with': None, 'splits': {}, 'sounds': {},
                    'axles': None, 'wheel': None, 'wheels_put': False,
                    'sound_like': {}, 'liveries': [], 'kits': [], 'stock_name': '', 'kit_of': None}      # stand-in tyres for a model without wheels; a wheel model of their own
        fresh = copy.deepcopy(self.app)
        f = self.dir / 'carmaker.json'
        if f.is_file():
            try:
                self.app.update(json.loads(f.read_text(encoding='utf-8')))
            except ValueError as e:
                raise ProjectError(f'carmaker.json is damaged: {e}') from e
            doc = self.app.pop('doc', None)
            if doc is not None and self.app.pop('written', None) == digest(text):
                self.doc = doc           # with what car.toml has no place for, such as half-filled engine figures
            else:
                # car.toml was edited outside the app: that is the newer work, so it is kept as it stands from here on
                self.app = {**fresh, **{k: self.app[k] for k in ('converted_with', 'splits', 'sounds', 'axles', 'wheel', 'wheels_put', 'sound_like', 'liveries', 'kits', 'stock_name', 'kit_of') if k in self.app}}
        for s in ('project', 'source', 'car', 'body', 'maker', 'credits'):
            self.doc.setdefault(s, {})
        missing = [k for k in ('mod', 'label', 'model', 'title') if not self.doc['project'].get(k)]
        if missing:
            raise ProjectError('car.toml has no [project] ' + ', '.join(missing) + '.')
        self.inspection = self._json('work/inspection.json')
        if self.inspection and not self.app['parts']:
            self.app['parts'] = {o['name']: self._part_from_rules(o['name']) for o in self.inspection['objects']}

    @classmethod
    def create(cls, folder, source, title, author):
        folder = Path(folder).expanduser().resolve()
        src = Path(source).expanduser()
        title = one_line(title)
        if not title:
            raise ProjectError('Give the car a name first.')
        if not src.is_file():
            raise ProjectError(f'{src} was not found.')
        if folder.exists() and any(folder.iterdir()):
            raise ProjectError(f'The folder {folder} already has something in it. Choose another name, or open that project.')
        new = not folder.exists()
        try:
            model = bring_in(src, folder / 'references')
            for d in ('work', 'textures', 'previews', 'dist'):
                (folder / d).mkdir(exist_ok=True)
        except Exception:
            if new:
                shutil.rmtree(folder, ignore_errors=True)
            raise
        year = re.search(r'\b(19|20)\d\d\b', title)
        name = slug(title, 24)
        stem = slug(re.sub(r'\b(19|20)\d\d\b', '', title), 20)
        doc = {'project': {'title': title, 'mod': name, 'label': name, 'model': stem},
               'source': {'file': model.relative_to(folder).as_posix(), 'up': 'z', 'max_texture': 2048, 'bake_paint_ao': 2048},
               'wheel': {'label': stem + '_rim', 'brand': 'Custom'},
               'maker': {}, 'pictures': {'yaw': 35, 'samples': 24}, 'credits': {'version': '1.0'},
               'car': {'name': title, 'fit_body': 'no'}, 'body': {}, 'paints': {'Red': '#B3121A'}, 'dealer': {'for_sale': 'yes'}}
        if year:
            doc['car']['year'] = int(year[0])
        (folder / 'car.toml').write_text(tomlw.dumps(doc), encoding='utf-8')
        p = cls(folder)
        p.app.update(made_here=True, credits={'converter': author, 'author': '', 'licence': '', 'url': ''}, kind='production', base_materials=[])
        p.save()
        return p

    def _json(self, name):
        try:
            return json.loads((self.dir / name).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return None

    # ------------------------------------------------------------------ after the model was read
    def after_import(self):
        self.inspection = self._json('work/inspection.json')
        if not self.inspection:
            raise ProjectError('The model could not be read: see the messages above.')
        objects, mats = self.inspection['objects'], self.inspection['materials']
        if not self.app['made_here']:
            self.app['parts'] = {o['name']: self._part_from_rules(o['name']) for o in objects}
            self._split_roles()
            return self.save()
        self.app['parts'] = guess.part_roles(objects)
        self._split_roles()
        self.app['materials'] = {m: {'role': r} for m, r in guess.material_roles(mats).items()}
        for m, pick in self.app['materials'].items():       # rims are metal unless their material says something else
            if pick['role'] == 'plain' and {self.app['parts'][o['name']] for o in objects if m in o['mats']} == {'rim'}:
                pick['role'] = 'chrome'
        where, sure = guess.front(objects, {m: v['role'] for m, v in self.app['materials'].items()})
        self.doc['source']['front'] = where
        self.app['front_sure'] = sure
        extras = (self.inspection.get('asset') or {})
        extras = extras.get('extras', {}) if isinstance(extras, dict) else {}
        if isinstance(extras, dict):
            c = self.app['credits']
            author = re.match(r'\s*([^()]*?)\s*(?:\((https?://[^)]+)\))?\s*$', str(extras.get('author', '')))
            c['author'] = c['author'] or (author[1] if author else str(extras.get('author', '')))
            c['licence'] = c['licence'] or re.sub(r'\s*\(http.*', '', str(extras.get('license', '')))
            c['url'] = c['url'] or str(extras.get('source', ''))
        self.save()

    # ------------------------------------------------------------------ a model without wheels, and wheels from another model
    def _axles(self, q):
        src = self.doc['source']
        if q == 'guess':
            from . import arches, lampfit
            if not src.get('front'):
                raise ProjectError('Choose which way the car faces first.')
            try:
                places, sure = arches.guess(arches.turned(lampfit.surfaces(self.dir / 'work/view.glb'), src.get('up') or 'z', src['front']))
            except (OSError, ValueError, LookupError) as e:
                raise ProjectError('The model could not be measured. Read it again.') from e
            return dict(places, sure=sure)
        if q is None:
            return None
        out = {k: q.get(k) for k in PLACES}
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in out.values()):
            raise ProjectError('The wheels have no proper place.')
        if out['front'] - out['rear'] < 2 * out['radius'] or min(out['radius'], out['width'], out['side']) <= 0:
            raise ProjectError('The wheels would stand in each other there.')
        return {**{k: round(float(v), 5) for k, v in out.items()}, 'sure': True}

    def _turned(self, before):
        """The car's front or up axis has changed: the wheels stay where they are on a car that is only turned round."""
        now, a = self._facing(), self.app['axles']
        if not a or now == before or not now[0]:
            return
        ring = ['-y', 'x', 'y', '-x']
        if now[1] == before[1] and before[0] and (ring.index(now[0]) - ring.index(before[0])) % 4 == 2:
            self.app['axles'] = {**a, 'front': -a['rear'], 'rear': -a['front'], 'mid': -a['mid']}
        else:
            self.app['axles'] = self._axles('guess')

    def _facing(self):
        return tuple((self.doc['source'].get(k) or d).lstrip('+') for k, d in (('front', ''), ('up', 'z')))

    def plan_wheel(self, q):
        """Write what Blender has to do with a wheel model: a new one, or the present one with other wishes."""
        old = self.app['wheel'] or {}
        if q.get('file'):
            src = Path(str(q['file'])).expanduser()
            if not src.is_file():
                raise ProjectError(f'{src} was not found.')
            file = bring_in(src, self.dir / 'references/wheel')
            want = dict(file=file.relative_to(self.dir).as_posix(), tyre=None, flip=False)
        elif old:
            file, want = self.dir / old['file'], {k: old.get(k) for k in ('file', 'tyre', 'flip')}
            if not file.is_file():
                raise ProjectError('The wheel model is no longer in the project. Choose it again.')
        else:
            raise ProjectError('Choose a wheel model first.')
        tyre = q.get('tyre', want['tyre'])
        if not (tyre in (None, 'none', 'best') or isinstance(tyre, (int, float)) and 0.3 <= tyre <= 0.97):
            raise ProjectError('The tyre must begin between 30 and 97 % of the wheel.')
        want.update(tyre=tyre, flip=bool(q.get('flip', want['flip'])))
        job = dict(want, file=str(file), kn5=str(KN5), tyre_name=guess._TYRE.pattern, drop_name=guess._DROP.pattern)
        (self.dir / 'work/wheel_job.json').write_text(json.dumps(job), encoding='utf-8')
        return want

    def take_wheel(self, want):
        made = self._json('work/wheel.json')
        if not made:
            raise ProjectError('The wheel could not be read: see the messages above.')
        old = self.app['wheel'] or {}
        same = old.get('file') == want['file']
        picks = {r['was']: r for r in old.get('materials', [])} if same else {}
        rows = []
        for m in made['materials']:
            dark = m['base'] and max(m['base'][:3]) < 0.04 and not m['textured']
            role = 'plain' if dark or re.search(r'rubber|plastic|caliper|disc|disk|brake', m['was'], re.I) else 'chrome'
            was = picks.get(m['was'], {})
            rows.append({**m, 'role': was.get('role', role), **({'color': was['color']} if was.get('color') else {})})
        if want['tyre'] == 'best':      # from here on the place it chose, for the slider
            want = {**want, 'tyre': made['cut'] or 0.7 if made['tyre'] == 'cut' else None}
        self.app['wheel'] = dict(want, materials=rows, tris=made['tris'], tyre_found=made['tyre'], credit=old.get('credit', '') if same else _made_by(self.dir / want['file']),
                                 made=hashlib.sha256((self.dir / 'work/wheel.glb').read_bytes()).hexdigest()[:16])
        self.app['parts_changed'] = True
        self.save()

    def _change_wheel(self, q):
        w = self.app['wheel']
        if q is None or not w:
            self.app['wheel'] = None
            return
        if 'credit' in q:
            w['credit'] = one_line(q['credit'])[:200]
        for row in w['materials']:
            pick = q.get('materials', {}).get(row['name'])
            if pick:
                if pick.get('role') in ('chrome', 'plain'):
                    row['role'] = pick['role']
                if 'color' in pick:
                    row.pop('color', None)
                    if re.fullmatch(r'#[0-9a-fA-F]{6}', pick['color'] or ''):
                        row['color'] = pick['color']

    def plan_wheels(self):
        """Write what must stand on the car before carkit looks at it. Gives whether Blender has anything to do."""
        if not (self.app['axles'] or self.app['wheel'] or self.app['wheels_put']):
            return False
        src = self.doc['source']
        inch = re.search(r'R\s*(\d\d(?:\.\d)?)', str(self.doc.get('tires', {}).get('front', '')), re.I)
        job = dict(axles=self.app['axles'], up=src.get('up') or 'z', front=src['front'], wheelbase_m=src.get('wheelbase_m'), rim=bool(self.app['wheel']),
                   tyres=[n for n, r in self.app['parts'].items() if r == 'tyre'], rim_m=float(inch[1]) * 0.0127 if inch else None)
        if not (self.app['axles'] or job['tyres']):
            raise ProjectError('Mark the four tyres, or say that the model has no wheels.')
        (self.dir / 'work/wheels_put.json').write_text(json.dumps(job), encoding='utf-8')
        return True

    # ------------------------------------------------------------------ wheels cut into tyre and rim
    def _split_roles(self):
        for row in self.app['splits'].values():
            self.app['parts'].update({n: kind for kind in ('tyre', 'rim') for n in row[kind] if n in self.app['parts']})

    def whole(self, part):
        """The uncut part that this piece was cut from, or the part itself."""
        return next((k for k, row in self.app['splits'].items() if part in row['tyre'] + row['rim']), part)

    def plan_splits(self, cuts, undo=(), fresh=False):
        """Write what Blender has to cut. fresh: the model was just read again, so nothing is cut in it yet."""
        want = {k: row['asked'] for k, row in self.app['splits'].items()}
        known = {o['name'] for o in (self.inspection or {}).get('objects', [])}
        for part, cut in cuts.items():
            if part not in known and part not in self.app['splits']:
                raise ProjectError('That part is not on the car.')
            if cut is not None and not (isinstance(cut, (int, float)) and 0.3 <= cut <= 0.97):
                raise ProjectError('The tyre must begin between 30 and 97 % of the wheel.')
            want[self.whole(part)] = cut
        for part in undo:
            want.pop(self.whole(part), None)
        f = self.dir / 'work/splits.json'
        if not want and not self.app['splits']:
            f.unlink(missing_ok=True)
            return
        side = 0 if 'y' in (self.doc['source'].get('front') or '-y') else 1
        f.write_text(json.dumps(dict(side=side, want=want, made={} if fresh else self.app['splits'])), encoding='utf-8')

    def take_splits(self):
        """Take over what Blender has cut. Gives the parts that could not be cut."""
        job = self._json('work/splits.json')
        if job is None:
            return []
        old = self.app['splits']
        self.app['splits'] = {k: {**row, 'asked': job['want'][k], 'role': old.get(k, {}).get('role') or self.app['parts'].get(k, 'wheel')} for k, row in job['made'].items()}
        return job.get('failed', [])

    def after_split(self):
        before, old = dict(self.app['parts']), dict(self.app['splits'])
        failed = self.take_splits()
        self.inspection = self._json('work/inspection.json')
        self.app['parts'] = {o['name']: before.get(o['name']) or old.get(o['name'], {}).get('role') or 'body' for o in self.inspection['objects']}
        self._split_roles()
        self.app['only_part'] = {k: v for k, v in self.app['only_part'].items() if k in self.app['parts']}
        self.app['parts_changed'] = True
        self.save()
        return failed

    def look_again(self):
        self.inspection = self._json('work/inspection.json') or self.inspection

    def zips(self):
        return sorted((self.dir / 'dist').glob('*.zip')) if (self.dir / 'dist').is_dir() else []

    def pictures(self):
        """{name: file} of all pictures that can go on the car's page."""
        label = self.doc['project']['label']
        dealer = {f'dealer-{g}.png': self.dir / 'work/pictures' / g / f'{label}.png' for g in ('gt3r', 'gt4r')}
        return {**{x['name']: self.dir / 'previews' / x['name'] for x in self.shots()}, **{k: f for k, f in dealer.items() if f.is_file()}}

    def shots(self):
        d = self.dir / 'previews'
        return [dict(name=f.name, at=int(f.stat().st_mtime)) for f in sorted(d.glob('gt[34]r-*.png'))] if d.is_dir() else []

    def _part_from_rules(self, name):
        parts = self.doc['source'].get('parts', {})
        for role, key in (('delete', 'delete'), ('tyre', 'tyres'), ('rim', 'rim'), ('wheel', 'wheels')):
            if parts.get(key) and re.search(parts[key], name, re.I):
                return role
        return 'body'

    # ------------------------------------------------------------------ materials
    def _rule_for(self, key):
        return next((r for r in self.app['base_materials'] if re.search(r['match'], key, re.I)), None)

    def materials(self):
        """Every material on the car with its present role, for the list in the app."""
        if not self.inspection:
            return []
        out = []
        for name, info in self.inspection['materials'].items():
            users = [o for o in self.inspection['objects'] if name in o['mats']]
            if not users:
                continue
            pick = self.app['materials'].get(name)
            row = {'name': name, 'parts': [o['name'] for o in users], 'faces': sum(o['faces'] for o in users),
                   'textured': bool(info.get('textures')), 'base': info.get('base'), 'source_alpha': info.get('alpha')}
            if pick:
                row.update(pick, by='you')
            else:
                rule = self._rule_for(('rim' if self.app['parts'].get(users[0]['name']) == 'rim' else users[0]['name']) + '/' + name)
                row.update(role=role_of(rule['name']) if rule else 'plain', by='car.toml', **({'alpha': rule['alpha']} if rule and 'alpha' in rule else {}))
            out.append(row)
        return sorted(out, key=lambda r: -r['faces'])

    def new_layouts(self):
        """What will not keep the model's own texture layout, so that skins made for the model do not fit: [{material, part,
        kept}]. Paint without a picture is laid out anew for its shading. kept: the model has a picture that could be kept."""
        if not self.inspection:
            return []
        def lost(pick, info):
            pictured, role = info.get('pictured', bool(info.get('textures'))), pick.get('role')
            gone = pictured and (pick.get('color') or role == 'paint' and pick.get('flat'))
            return role in ('paint', 'livery') and (gone or role == 'paint' and not pictured), bool(pictured)
        mats, out = self.inspection['materials'], []
        own = {p: x for p, x in self.app['only_part'].items() if self.app['parts'].get(p) != 'rim'}
        on = {o['name']: o['mats'] for o in self.inspection['objects'] if self.app['parts'].get(o['name'], 'body') == 'body'}
        for row in self.materials():
            pick = row
            if row['by'] == 'car.toml' and (rule := self._rule_for(next((p for p in row['parts'] if p in on), row['parts'][0]) + '/' + row['name'])):
                pick = {**row, 'color': None if 'texture' in rule or not rule.get('drop_texture', True) else rule.get('color')}
            yes, kept = lost(pick, mats[row['name']])
            if yes and any(p in on and p not in own for p in row['parts']):
                out.append(dict(material=row['name'], part=None, kept=kept))
        for part, pick in own.items():
            for m in on.get(part, []):
                yes, kept = lost(pick, mats.get(m, {}))
                if yes:
                    out.append(dict(material=m, part=part, kept=kept))
        return out

    def _rule(self, match, pick, info, suffix=''):
        role = pick.get('role', 'plain')
        rule_colour = pick.get('flat') or pick.get('color')
        rule = {'match': match, 'name': guess.ROLES[role] + suffix}
        alpha = pick.get('alpha')
        if role == 'paint' and info.get('blend') == 'BLENDED' and (rule_colour or not info.get('pictured', bool(info.get('textures')))):
            alpha = 'opaque'         # carkit shades paint without a picture, and Blender refuses that for a see-through material
        if alpha in (None, '') and role == 'glass' and (info.get('alpha') or 1) >= 0.95 and not info.get('textures'):
            alpha = 0.3              # glass modelled as solid would hide the inside
        if isinstance(alpha, (int, float)) and not isinstance(alpha, bool):
            rule['alpha'] = min(1.0, max(0.0, float(alpha)))
        elif alpha in ('mask', 'texture', 'opaque') and (alpha == 'opaque' or info.get('textures')):
            rule['alpha'] = alpha
        if re.fullmatch(r'#[0-9a-fA-F]{6}', pick.get('color') or ''):
            rule['color'] = pick['color']
        elif role == 'paint' and pick.get('flat'):
            rule['color'] = '#FFFFFF'    # drops the picture: carkit then bakes shading into plain paint
        return rule

    def material_rules(self):
        mats = (self.inspection or {}).get('materials', {})
        rules = []
        for row in (self.app['wheel'] or {}).get('materials', []):
            rules.append(self._rule(f'^rim/{re.escape(row["name"])}$', row, {}, f'_w{row["name"].rsplit("_", 1)[1]}'))
        for i, (part, pick) in enumerate(sorted(self.app['only_part'].items())):
            o = next((o for o in (self.inspection or {}).get('objects', []) if o['name'] == part), None)
            for m in o['mats'] if o else []:
                where = 'rim' if self.app['parts'].get(part) == 'rim' else re.escape(part)
                rules.append(self._rule(f'^{where}/{re.escape(m)}$', pick, mats.get(m, {}), f'_x{i + 1}'))
        for name, pick in self.app['materials'].items():
            if name in mats:
                rules.append(self._rule(f'/{re.escape(name)}$', pick, mats[name]))
        rules += self.app['base_materials']
        if self.app['made_here']:
            rules.append({'match': '.*', 'name': guess.ROLES['plain']})
        return rules

    # ------------------------------------------------------------------ lamps
    def lamp_list(self):
        """The lamps as the app shows them: a rear lamp is one entry, though the games keep its tail and brake light apart."""
        return self.app['lamps'] if self.app['lamps'] is not None else lamps_from_toml(self.doc.get('lamps', {}))

    # ------------------------------------------------------------------ writing
    def car_toml(self):
        d = copy.deepcopy(self.doc)
        parts = self.app['parts']
        if parts and (self.app['made_here'] or self.app['parts_changed']):
            by = {r: [n for n, v in parts.items() if v == r] for r in guess.PARTS}
            old = by['wheel'] + by['rim'] + by['tyre']       # all of these come off the body
            tyres = STAND_INS if self.app['axles'] else by['tyre']
            rim = [OWN_RIM] if self.app['wheel'] else by['rim']
            d['source']['parts'] = {'tyres': exactly(tyres), 'wheels': exactly(list(dict.fromkeys(old + tyres + rim))),
                                    'rim': exactly(rim), 'delete': exactly(by['delete'])}
        rules = self.material_rules()
        if rules:
            d['materials'] = rules
        if self.app['lamps'] is not None:
            d.pop('lamps', None)
            lamps = lamps_to_toml(self.app['lamps'])
            if lamps:
                d['lamps'] = lamps
        if self.app['made_here']:
            self._names(d)
            self._measures(d)
        # the engine: with every figure given carkit makes the torque curve, otherwise the donor's engine stays
        engine = d.get('engine', {})
        whole = engine.get('redline_rpm') and (engine.get('curve') or all(engine.get(k) for k in ENGINE))
        if self.app['made_here'] and not whole:
            d.pop('engine', None)
            if self.app['curve_here']:
                for k in ('curve', 'max_rpm', 'idle_rpm'):
                    d.get('powertrain', {}).pop(k, None)
                for k in ('cd', 'frontal_area_m2'):
                    d['body'].pop(k, None)
        elif self.app['made_here']:
            # carkit fits the top speed on the packed car and can only set what has a section there: without this one it
            # would fit the drag to the donor's engine
            d.setdefault('powertrain', {})['max_rpm'] = round(engine['redline_rpm'])
            if not engine.get('curve'):
                from . import curves
                made = curves.written(engine)
                if made:
                    engine['curve'] = made
        own = any(self.app['sounds'].get(k) for k in snd.LOOPS)
        for game, x in self.app['sound_like'].items():       # another disc car's engine; loops of their own go before it
            if not own:
                d.setdefault('powertrain', {}); d.setdefault(game, {}).setdefault('powertrain', {})['sound_id'] = x['id']
        snd.sections(d, self.app['sounds'], d['project']['label'])
        return {k: v for k, v in d.items() if v != {}}

    # ------------------------------------------------------------------ the car's own sounds
    def change_sounds(self, q):
        s = copy.deepcopy(self.app['sounds'])
        kind = q.get('kind')
        if kind in snd.LOOPS:
            rows = s.setdefault(kind, [])
            for f in q.get('add', []):
                rows.append({'file': self._bring_sound(f, kind), 'rpm': snd.revs(f)})
            if 'rows' in q:
                known = {r['file'] for r in rows}
                rows[:] = [{'file': r['file'], 'rpm': int(r['rpm']) if r.get('rpm') else None} for r in q['rows'] if r.get('file') in known]
            if len(rows) > 64:
                raise ProjectError('A sound takes at most 64 loops.')
            if any(r['rpm'] is not None and not 200 <= r['rpm'] <= 32000 for r in rows):
                raise ProjectError('The revs of a loop must lie between 200 and 32000.')
            rows.sort(key=lambda r: r['rpm'] or 0)
            if not rows:
                del s[kind]
        elif kind in snd.EFFECTS:
            s.pop(kind, None)
            if q.get('file'):
                s[kind] = self._bring_sound(q['file'], kind)
        if 'fade' in q:
            s['fade'] = min(500, max(0, int(q['fade'])))
        self.app['sounds'] = s
        self.save()

    # ------------------------------------------------------------------ liveries and body kits
    def change_looks(self, q):
        """add: a new livery's name. livery: a key, with what changes in it (None: remove it). kits: [{dir, name}]."""
        rows = copy.deepcopy(self.app['liveries'])
        if q.get('add'):
            name = one_line(q['add']).replace('=', '-')[:40]
            if not name:
                raise ProjectError('Give the livery a name first.')
            key, n = slug(name, 24) or 'livery', 2
            while any(x['key'] == key for x in rows):
                key = f'{slug(name, 20) or "livery"}_{n}'; n += 1
            rows.append(dict(key=key, name=name, author=(self.app['credits'] or {}).get('converter', ''), paint=0, pictures={}))
        if q.get('livery'):
            x = next((x for x in rows if x['key'] == q['livery']), None)
            if x is None:
                raise ProjectError('This livery is gone.')
            if q.get('remove'):
                rows.remove(x)
            if one_line(q.get('name') or ''):
                x['name'] = one_line(q['name']).replace('=', '-')[:40]      # its folder keeps its name: saves know the livery by it
            if 'author' in q:
                x['author'] = one_line(q['author'] or '')[:80]
            if 'paint' in q:
                x['paint'] = max(0, min(len(self.doc.get('paints', {})) - 1, int(q['paint'])))
            if 'chip' in q:
                found = re.findall(r'#[0-9a-fA-F]{6}', q['chip'] or '')[:4]
                x['chip'] = ', '.join(found)
            for tex, f in (q.get('pictures') or {}).items():
                if tex not in looks.template(self):
                    raise ProjectError('The car has no such texture.')
                x['pictures'] = {k: v for k, v in x['pictures'].items() if looks.same(k, [tex]) != tex}
                if f:
                    x['pictures'][tex] = self._bring_picture(f, x['key'])
        self.app['liveries'] = rows
        if 'kits' in q:
            if self.app['kit_of'] and q['kits']:
                raise ProjectError('This car is itself a body kit. Add the kits to the main car.')
            kits = []
            for k in q['kits']:
                other = Project(k['dir'])
                name = one_line(k.get('name') or '').replace('=', '-')[:24]
                if other.dir == self.dir or any(Path(x['dir']) == other.dir for x in kits):
                    raise ProjectError('This car is in the list already.')
                if other.app['kits']:
                    raise ProjectError(f'{other.doc["project"]["title"]} has body kits of its own, so it cannot be one.')
                mine = [self.doc['project']] + [Project(x['dir']).doc['project'] for x in kits]
                for key, what in (('label', 'label'), ('model', 'model name'), ('mod', 'mod folder')):
                    if any(other.doc['project'][key] == m[key] for m in mine):
                        raise ProjectError(f'{other.doc["project"]["title"]} has the same {what} as another car here. Use "Start a new kit" instead.')
                kits.append(dict(dir=str(other.dir), name=name or other.doc['project']['title'][:24]))
            if len({k['name'].lower() for k in kits}) < len(kits):
                raise ProjectError('Two kits have the same name.')
            self.app['kits'] = kits
        if 'stock_name' in q:
            self.app['stock_name'] = one_line(q['stock_name'] or '').replace('=', '-')[:24]
        self.save()

    def _bring_picture(self, f, key):
        return looks.bring_picture(self.dir, f, key)

    def start_kit(self, name):
        """A copy of this car as a project of its own, to change its parts or figures: added to the kits here."""
        name = one_line(name or '').replace('=', '-')[:24]
        if not name:
            raise ProjectError('Give the kit a name first, such as Kit B.')
        if self.app['kit_of']:
            raise ProjectError('This car is itself a body kit. Start new kits from the main car.')
        if any(k['name'].lower() == name.lower() for k in self.app['kits']):
            raise ProjectError('Two kits have the same name.')
        me = self.doc['project']
        to = self.dir.with_name(f'{self.dir.name}-{re.sub(r"[^A-Za-z0-9]+", "-", ascii_name(name)).strip("-") or "Kit"}')
        if to.exists():
            raise ProjectError(f'The folder {to} is there already.')
        tail = slug(name, 10) or 'kit'
        taken = [me] + [Project(k['dir']).doc['project'] for k in self.app['kits'] if (Path(k['dir']) / 'car.toml').is_file()]
        new = {}
        for key, most in (('mod', 24), ('label', 24), ('model', 20)):
            stem, n = f'{me[key][:most - len(tail) - 1].rstrip("_")}_{tail}', 2
            while any(stem == t[key] for t in taken):
                stem = f'{me[key][:most - len(tail) - 3].rstrip("_")}_{tail}{n}'; n += 1
            new[key] = stem
        try:
            skip = {'dist', 'gt3r', 'gt4r', 'previews', 'liveries'}
            shutil.copytree(self.dir, to, ignore=lambda d, names: [n for n in names if (Path(d) == self.dir and n in skip) or
                            (Path(d) == self.dir / 'work' and n in ('pictures', 'shots', 'livery-template', 'conversion.json', 'result.json', 'uploads.json', 'built.json'))])
            for d in ('previews', 'dist'):
                (to / d).mkdir()
            kit = Project(to)
            kit.doc['project'] = {**me, **new, 'title': f'{me["title"]} {name}'}
            kit.doc['car']['name'] = f'{self.doc["car"].get("name") or me["title"]} {name}'
            if kit.doc.get('wheel', {}).get('label'):
                kit.doc['wheel']['label'] = f'{new["model"]}_rim'
            kit.app.update(kits=[], liveries=[], stock_name='', converted_with=None, kit_of=dict(dir=str(self.dir), title=me['title']))
            kit.app['converted_with'] = ''
            kit.save()
        except Exception:
            shutil.rmtree(to, ignore_errors=True)
            raise
        self.app['kits'] = [*self.app['kits'], dict(dir=str(to), name=name)]
        self.save()
        return kit

    def kit_rows(self):
        out = []
        for k in self.app['kits']:
            row = dict(k, title='', state='The project was not found')
            try:
                other = Project(k['dir'])
                stop = any(must for step in other.todo().values() for must, _ in step)
                row.update(title=other.doc['project']['title'], state='unfinished' if stop else 'ready' if other.built() else 'will be made')
            except (ProjectError, OSError, KeyError):
                pass
            out.append(row)
        return out

    def built(self):
        return bool(self.zips()) and (self._json('work/built.json') or {}).get('key') == looks.built_key(self)

    def _bring_sound(self, f, kind):
        f = Path(f).expanduser()
        if not f.is_file() or f.suffix.lower() not in snd.AUDIO:
            raise ProjectError(f'{f.name} is not a sound file: use WAV, FLAC, Ogg or MP3.')
        if kind in snd.EFFECTS and (f.stat().st_size > 8 << 20 or f.suffix.lower() in ('.aif', '.aiff')):
            raise ProjectError('This sound must be WAV, FLAC, Ogg or MP3, at most 8 MB and 20 seconds.')
        to = self.dir / 'sounds' / kind / (slug(f.stem, 60) + f.suffix.lower())
        if to.resolve() != f.resolve():
            n = 2
            while to.exists() and to.read_bytes() != f.read_bytes():
                to = to.with_name(f'{slug(f.stem, 56)}_{n}{f.suffix.lower()}'); n += 1
            to.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, to)
        return to.relative_to(self.dir).as_posix()

    def sound_problem(self):
        for kind, name in snd.LOOPS.items():
            revs = [r['rpm'] for r in self.app['sounds'].get(kind, [])]
            if None in revs:
                return f'{name} sound: fill in the revs of every loop.'
            if len(set(revs)) < len(revs):
                return f'{name} sound: two loops have the same revs.'
        return None

    def sounds_made(self):
        s = self.app['sounds']
        d = self.dir / 'work/sounds'
        try:
            return (d / 'key').read_text() == snd.key(s, self.dir) and [k for k in snd.LOOPS if s.get(k)]
        except OSError:
            return False

    def _measures(self, d):
        """The converted body's own measures, for those not filled in: they fit it better than the donor's."""
        c = self._json('work/conversion.json')
        if d['source'].get('wheelbase_m'):
            d['body'].setdefault('wheelbase_mm', round(d['source']['wheelbase_m'] * 1000))
        for key, got in (('length_mm', 'length_m'), ('width_mm', 'width_m'), ('height_mm', 'height_m'), ('front_track_mm', 'track_front_m'), ('rear_track_mm', 'track_rear_m')):
            if c and c.get(got):
                d['body'].setdefault(key, round(c[got] * 1000))

    def _names(self, d):
        title = d['project']['title']
        d['car'].setdefault('name', title)
        mk, name = d['maker'], one_line(d['maker'].get('name', ''))
        if name:
            country = mk.pop('country_name', None)
            code, region = COUNTRIES.get(country, ('US', 'us'))
            plain = ascii_name(name).lower()
            plain = {'mercedes': 'mercedes-benz', 'vw': 'volkswagen', 'mg rover': 'mg'}.get(plain, plain)
            mk.update(name=name, key=slug(name), region=region, country=code, description=one_line(mk.get('description') or f'{name} cars.'))
            for game in ('gt3r', 'gt4r'):
                mk[game] = plain not in DEALERS[game] if self.app['dealer'] == 'auto' else self.app['dealer'] == 'bring'
            d['car']['maker'] = name
            if plain == 'mercedes-benz':
                d.setdefault('gt4r', {}).setdefault('car', {})['maker'] = 'Mercedes'      # GT4's own name for it
        else:
            d.pop('maker')
        kinds = KINDS.get(self.app['kind'], KINDS['production'])
        for game, k in zip(('gt3r', 'gt4r'), kinds):
            d.setdefault(game, {}).setdefault('car', {})['category'] = k
        c = self.app['credits']
        who, by, licence, url = (one_line(c.get(k) or '') for k in ('converter', 'author', 'licence', 'url'))
        wheel = one_line((self.app['wheel'] or {}).get('credit') or '')
        d['credits'].update(
            author=(f'{who} (conversion), ' if who else '') + f'model by {by or "an unknown author"}' + (f', wheels by {wheel}' if wheel else ''),
            licence=licence or 'not stated',
            description=one_line(d['credits'].get('description') or title),
            readme=f'{title} - GT3 Revisited / GT4 Revisited conversion\n' + (f'Converted by {who}.\n' if who else '')
                   + f'\nCredits: the 3D model is by {by or "an unknown author"}' + (f' ({url})' if url else '')
                   + (f', licensed {licence}' if licence else ', licence not stated') + '.\n'
                   + (f'The wheels are by {wheel}.\n' if wheel else '')
                   + (f'{name} and its model names are trademarks of their owner. ' if name else '')
                   + 'This is a fan-made mod, not affiliated with or endorsed by any car maker.\n')

    def save(self):
        text = tomlw.dumps(self.car_toml())
        tomllib.loads(text)
        f, old = self.dir / 'car.toml', self.dir / 'car.toml.before-app'
        if not self.app['made_here'] and not old.exists():
            shutil.copy2(f, old)         # a hand-made file loses its comments when it is rewritten
        for path, body in ((f, text), (self.dir / 'carmaker.json', json.dumps({**self.app, 'doc': self.doc, 'written': digest(text)}, indent=1, ensure_ascii=False))):
            tmp = path.with_name(path.name + '.new')
            tmp.write_text(body, encoding='utf-8')
            tmp.replace(path)

    # ------------------------------------------------------------------ changes from the app
    def change(self, body):
        before = self._facing()
        if 'tuning' in body:
            from . import tuning
            g = self.doc.setdefault('gt4r', {})
            for name, kv in tuning.sections(body['tuning'], lambda n: g.get(n, {})).items():
                g.pop(name, None)
                if kv:
                    g[name] = kv
        for path, value in body.get('set', {}).items():
            keys = path.split('.')
            if path in ('tires.front', 'tires.rear') and value:
                from . import tuning
                value = tuning.tyre(value)
            if path in ('powertrain.layout', 'powertrain.aspiration', 'powertrain.displacement'):
                value = str(value or '')[:40]
                if re.search(r'\s#', value):
                    raise ProjectError('The games take " #" for the start of a comment. Write it without #.')
                self.doc.setdefault('powertrain', {}).pop(keys[1], None)
                if one_line(value):
                    self.doc['powertrain'][keys[1]] = one_line(value)
                continue
            if keys[0] not in ('project', 'source', 'car', 'body', 'engine', 'drivetrain', 'tires', 'reference', 'maker', 'wheel', 'dealer',
                               'pictures', 'credits', 'gt3r', 'gt4r') or path == 'source.file' or (keys[0] == 'project' and path != 'project.title') or len(keys) < 2:
                raise ProjectError(f'{path} cannot be changed here.')
            at = self.doc
            for k in keys[:-1]:
                at = at.setdefault(k, {})
            if isinstance(value, str):
                value = one_line(value)
            if path == 'drivetrain.reverse' and value not in ('', None):
                if not isinstance(value, (int, float)) or not 0.1 <= abs(value) <= 20:      # GT4 takes less than 0.1 for "not given"
                    raise ProjectError('The reverse gear ratio must lie between 0.1 and 20.')
                value = abs(value)
            if value in ('', None):
                if path == 'project.title':
                    raise ProjectError('The mod needs a name.')
                at.pop(keys[-1], None)
            else:
                at[keys[-1]] = value     # a new title leaves the label alone: another label is another car to the games
        if 'axles' in body:
            self.app['axles'] = self._axles(body['axles']); self.app['parts_changed'] = True
        else:
            self._turned(before)
        if 'wheel' in body:
            self._change_wheel(body['wheel']); self.app['parts_changed'] = True
        if 'paints' in body:
            paints = {one_line(p['name']).replace('=', '-') or f'Colour {i + 1}': p['color'] for i, p in enumerate(body['paints'])
                      if re.fullmatch(r'#[0-9a-fA-F]{6}', p.get('color', ''))}
            self.doc['paints'] = paints or {'White': '#FFFFFF'}
        if 'parts' in body:
            known = {o['name'] for o in (self.inspection or {}).get('objects', [])}
            for name, role in body['parts'].items():
                if name in known and role in guess.PARTS:
                    self.app['parts'][name] = role; self.app['parts_changed'] = True
        for key in ('materials', 'only_part'):
            for name, pick in body.get(key, {}).items():
                if pick is None:
                    self.app[key].pop(name, None)
                elif pick.get('role') in guess.ROLES:
                    self.app[key][name] = {k: pick[k] for k in ('role', 'alpha', 'color', 'flat') if pick.get(k) not in (None, '')}
        if 'lamps' in body:
            self.app['lamps'] = [clean_lamp(x) for x in body['lamps']]
        if 'exhausts' in body:
            text, model = exhausts_to_text(body['exhausts']), self.doc.setdefault('gt4r', {}).setdefault('model', {})
            model['exhaust'] = text
            if not text:
                del model['exhaust']
                if not model:
                    del self.doc['gt4r']['model']
        if 'smoke' in body:
            g = self.doc.setdefault('gt4r', {})
            g.pop('exhaust_smoke', None)
            if body['smoke'] is not None:
                g['exhaust_smoke'] = clean_smoke(body['smoke'])
        if 'credits' in body and self.app['credits'] is not None:
            self.app['credits'].update({k: str(v)[:300] for k, v in body['credits'].items() if k in ('converter', 'author', 'licence', 'url')})
        if body.get('kind') in KINDS:
            self.app['kind'] = body['kind']
        if body.get('dealer') in ('auto', 'bring', 'no'):
            self.app['dealer'] = body['dealer']
        self.save()

    # ------------------------------------------------------------------ what the conversion depends on
    def shape_key(self):
        """Changes when the body must be converted again: anything carkit's prepare reads."""
        d = self.car_toml()
        cuts = {k: row['cut'] for k, row in self.app['splits'].items()}
        a, w = self.app['axles'], self.app['wheel']
        more = ([cuts] if cuts else []) + ([{k: a[k] for k in PLACES}] if a else []) + ([w['made']] if w else [])
        return json.dumps([d['source'], d.get('materials'), d.get('night')] + more, sort_keys=True)

    def hubs(self):
        """The four wheel quarters of the marked tyres (as carkit finds them): how many have a tyre, and the model's own wheelbase."""
        if not self.inspection:
            return None
        a = self.app['axles']
        if a:
            return dict(quarters=4, wheelbase=a['front'] - a['rear'])
        front = self.doc['source'].get('front', '')
        if (self.doc['source'].get('up') or 'z').lstrip('+') != 'z' or not front:
            return None
        tyres = [o for o in self.inspection['objects'] if self.app['parts'].get(o['name']) == 'tyre']
        if not tyres:
            return dict(quarters=0)
        ax = 1 if 'y' in front else 0
        lo = [min(o['lo'][i] for o in tyres) for i in range(3)]; hi = [max(o['hi'][i] for o in tyres) for i in range(3)]
        mid = [(a + b) / 2 for a, b in zip(lo, hi)]
        q = {(s, f) for o in tyres for s in (0, 1) for f in (0, 1)
             if (o['hi'][1 - ax] > mid[1 - ax] if s else o['lo'][1 - ax] < mid[1 - ax]) and (o['hi'][ax] > mid[ax] if f else o['lo'][ax] < mid[ax])}
        return dict(quarters=len(q), wheelbase=max(0, (hi[ax] - lo[ax]) - (hi[2] - lo[2])))

    def todo(self):
        """What still stands in the way, step by step: {step: [(must, text)]}."""
        out = {'parts': [], 'materials': [], 'details': [], 'lamps': [], 'extras': [], 'looks': [], 'finish': []}
        src = self.doc['source']
        if self.inspection:
            roles = set(self.app['parts'].values())
            if self.app['axles']:
                if not self.app['axles'].get('sure'):
                    out['parts'].append((False, 'The wheel arches were not all found. Check from the side that the wheels stand in them.'))
            elif 'tyre' not in roles:
                out['parts'].append((True, 'Mark the four tyres. If the model has no wheels, press “This model has no wheels”.'))
            else:
                h = self.hubs()
                if h and h['quarters'] < 4:
                    out['parts'].append((True, f'Tyres are marked at only {h["quarters"]} of the 4 corners.'))
            if 'rim' not in roles and not self.app['wheel']:
                out['parts'].append((False, "No rim is marked, so the car will wear its donor's wheels. You can add a wheel model of your own at any time."))
            if not src.get('front'):
                out['parts'].append((True, 'Choose which way the car faces.'))
            if not any(r['role'] in ('paint', 'livery') for r in self.materials()):
                out['materials'].append((False, 'No material is marked as paint, so the car cannot change colour.'))
        if not src.get('wheelbase_m'):
            out['details'].append((True, "Fill in the real car's wheelbase. The model is scaled by it."))
        for game, name in (('gt3r', 'GT3'), ('gt4r', 'GT4')):
            if not self.doc.get(game, {}).get('car', {}).get('donor'):
                out['details'].append((True, f'Choose a donor car from {name}.'))
        if self.app['made_here'] and not self.doc['maker'].get('name'):
            out['details'].append((True, "Fill in the car's maker."))
        given = [k for k in ENGINE if self.doc.get('engine', {}).get(k)]
        if self.doc.get('engine', {}).get('curve') and not self.doc['engine'].get('redline_rpm'):
            out['details'].append((False, "Fill in the engine's highest rpm, or its torque curve is not used."))
        elif given and len(given) < len(ENGINE) and not self.doc['engine'].get('curve'):
            out['details'].append((False, "Some engine figures are missing, so the donor's engine is used until all five are filled in."))
        if not self.lamp_list():
            out['lamps'].append((False, "No lamps yet. The donor's lamps are used, which will not line up with this body."))
        smoke = self.doc.get('gt4r', {}).get('exhaust_smoke')
        if self.sound_problem():
            out['extras'].append((True, self.sound_problem()))
        for x in self.app['liveries']:
            if not x['pictures']:
                out['looks'].append((True, f'Livery {x["name"]}: choose at least one painted picture, or remove it.'))
        for k in self.kit_rows():
            if k['state'] not in ('ready', 'will be made'):
                out['looks'].append((True, f'{k["name"]}: ' + ('open this kit and finish its steps.' if k['state'] == 'unfinished' else 'its project was not found.')))
        if smoke is not None and self.exhausts() == []:
            out['extras'].append((False, 'The smoke comes out of the exhaust pipes: place them on the car in the step before.'))
        if self.exhausts() == []:
            out['lamps'].append((False, 'No exhaust pipes placed yet. Without them GT4 shows no flames at the right place.'))
        return out

    def exhausts(self):
        """GT4's exhaust ends: [{at, dir}], or None when they are written in a way the app does not know."""
        return exhausts_from_text(self.doc.get('gt4r', {}).get('model', {}).get('exhaust', ''))

    def converted(self):
        c = self._json('work/conversion.json')
        if c:
            c['fresh'] = self.app['converted_with'] in (None, self.shape_key()) if not self.app['made_here'] else self.app['converted_with'] == self.shape_key()
        return c

    def view(self):
        from . import tuning
        zips = self.zips()
        return dict(dir=str(self.dir), doc=self.doc, app={k: v for k, v in self.app.items() if k not in ('converted_with', 'base_materials')},
                    parts=[dict(name=o['name'], role=self.app['parts'].get(o['name'], 'body'), faces=o['faces'], mats=o['mats'])
                           for o in (self.inspection or {}).get('objects', [])],
                    materials=self.materials(), new_layouts=self.new_layouts(), tuning=tuning.view(lambda n: self.doc.get('gt4r', {}).get(n, {})), lamps=self.lamp_list(), exhausts=self.exhausts(), hubs=self.hubs(), todo=self.todo(), converted=self.converted(),
                    textures=looks.textures(self), kits=self.kit_rows(), shots=self.shots(), sounds_made=self.sounds_made(), uploads=self._json('work/uploads.json') or {}, imported=(self.dir / 'work/view.glb').is_file() and bool(self.inspection),
                    sheet=(self.dir / 'work/pictures/sheet.png').is_file(), result=self._json('work/result.json'),
                    zips=[dict(name=z.name, size=z.stat().st_size) for z in zips])


def role_of(name):
    """The app's role for a material name written by hand, by the games' own order of words."""
    n = name.lower()
    if 'drl' in n:
        return 'drl'
    for role, words in (('paint', ('paint', 'body')), ('glass', ('glass', 'window')), ('chrome', ('chrome', 'metal')),
                        ('tail', ('brake', 'tail')), ('head', ('head', 'lamp', 'light')), ('livery', ('livery',))):
        if any(w in n for w in words):
            return role
    return 'plain'


# ---------------------------------------------------------------------------------------------- lamps
LAMP_KINDS = ('head', 'rear', 'tail', 'brake', 'drl')
LOOKS = {'head': dict(color=[1, 0.96, 0.88], power=12, scale=0.6), 'rear': dict(color=[1, 0.03, 0.01], power=4, scale=0.55),
         'tail': dict(color=[1, 0.03, 0.01], power=4, scale=0.55), 'brake': dict(color=[1, 0.03, 0.01], power=4, scale=0.7),
         'drl': dict(color=[1, 1, 1], power=4, scale=0.4)}


def clean_lamp(x):
    if not isinstance(x, dict) or x.get('kind') not in LAMP_KINDS:
        raise ProjectError('A lamp has an unknown kind.')
    out = {k: v for k, v in x.items() if k in ('kind', 'at', 'faces', 'color', 'power', 'scale', 'ring', 'strip', 'mirror', 'fade', 'glow',
                                              'across', 'test', 'expand', 'raw', 'brake')}
    if 'raw' not in out:
        points = out.get('at')
        flat = [v for p in points for v in p] if isinstance(points, list) and points else [None]
        faces = out.get('faces', [0, 0, 1])
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in [*flat, *faces]) or any(len(p) != 3 for p in points) or len(faces) != 3:
            raise ProjectError('A lamp has no proper place on the car.')
        out['at'] = [[round(float(v), 4) for v in p] for p in points]
        out = {**LOOKS[out['kind']], **out}
    return out


def clean_smoke(s):
    """GT4 R-Spec's [exhaust_smoke], kept inside what the game reads."""
    color = str(s.get('color') or 'black')
    if color not in ('black', 'gray', 'white') and not re.fullmatch(r'#[0-9a-fA-F]{6}', color):
        raise ProjectError('The smoke needs a colour.')
    out = {'color': color}
    for k, lo, hi, usual in (('amount', 0, 4, 1.0), ('idle', 0, 1, 0.08), ('size', 0.25, 3, 1.0)):
        v = s.get(k, usual)
        if not isinstance(v, (int, float)) or not math.isfinite(v):
            raise ProjectError('The smoke has a number missing.')
        out[k] = round(min(hi, max(lo, v)), 3)
    text = one_line(str(s.get('rpm') or ''))
    if text:
        pts = re.findall(r'(\d+)\s*:\s*(\d+(?:\.\d+)?)', text)
        if not pts or len(pts) > 24 or re.sub(r'(\d+)\s*:\s*(\d+(?:\.\d+)?)', '', text).strip(' ,') or any(float(b) > 100 for _, b in pts):
            raise ProjectError('Write the revs like this: 1400:0 1500:25 3000:80 (at most 24, up to 100 percent).')
        out['rpm'] = ' '.join(f'{a}:{b}' for a, b in sorted(pts, key=lambda x: int(x[0])))
    return out


def exhausts_from_text(text):
    out = []
    for part in filter(str.strip, str(text).split(',')):
        try:
            v = [float(x) for x in part.split()]
        except ValueError:
            return None
        if len(v) not in (3, 6) or not all(map(math.isfinite, v)):
            return None
        out.append({'at': v[:3], 'dir': v[3:] or [0.0, 0.0, -1.0]})
    return out


def exhausts_to_text(pipes):
    if not isinstance(pipes, list) or len(pipes) > 16:
        raise ProjectError('GT4 takes at most 16 exhaust pipes.')
    lines = []
    for p in pipes:
        v = [*p.get('at', []), *p.get('dir', [])] if isinstance(p, dict) else []
        if len(v) != 6 or not all(isinstance(x, (int, float)) and math.isfinite(x) for x in v) or not any(v[3:]):
            raise ProjectError('An exhaust pipe has no proper place or direction.')
        n = math.hypot(*v[3:])
        lines.append(' '.join(f'{x + 0:.3f}' for x in [*v[:3], *(x / n for x in v[3:])]))
    return ', '.join(lines)


def lamps_from_toml(lamps):
    out = []
    brakes = list(lamps.get('brake', []))
    for b in lamps.get('head', []):
        out.append(dict(b, kind='head'))
    for b in lamps.get('tail', []):
        twin = next((x for x in brakes if x.get('at') == b.get('at') and 'at' in b), None)
        if twin and not b.get('glow'):
            brakes.remove(twin); out.append(dict(b, kind='rear', brake=dict(twin)))
        else:
            out.append(dict(b, kind='drl' if b.get('glow') else 'tail'))
    return out + [dict(b, kind='brake') for b in brakes]


def lamps_to_toml(entries):
    out = {}
    for e in entries:
        b = {k: v for k, v in e.items() if k not in ('kind', 'brake')}
        kind = e['kind']
        if kind == 'rear':
            twin = dict(e.get('brake') or {k: v for k, v in b.items()})
            scale = b.get('scale', 0.55)
            twin.update({k: b[k] for k in ('at', 'faces', 'mirror') if k in b})
            if not e.get('brake'):
                twin.update(fade=True, scale=[round(v * 1.25, 3) for v in scale] if isinstance(scale, list) else round(scale * 1.25, 3))
            out.setdefault('tail', []).append(b); out.setdefault('brake', []).append(twin)
        elif kind == 'drl':
            out.setdefault('tail', []).append(dict(b, glow=True))
        else:
            out.setdefault(kind, []).append(b)
    return out
