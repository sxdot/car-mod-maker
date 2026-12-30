"""The cars on the user's own discs, read with the games' tools, and which of them suit a car best."""
import csv
import os
import re
import subprocess
import tempfile
from pathlib import Path

from . import settings

NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
_cache, _sounds = {}, {}


class DonorError(Exception):
    pass


def _run(cmd, timeout=90):
    try:
        r = subprocess.run([str(c) for c in cmd], capture_output=True, timeout=timeout, creationflags=NO_WINDOW,
                           env=settings.own_libraries_only(dict(os.environ)))
    except (OSError, subprocess.TimeoutExpired) as e:
        raise DonorError(f'{Path(cmd[0]).name} could not be run: {e}') from e
    text = (r.stdout + b'\n' + r.stderr).decode('utf-8', 'replace')
    if r.returncode != 0:
        raise DonorError(f'{Path(cmd[0]).name} could not read the disc: ' + (text.strip().splitlines() or ['no message'])[-1])
    return text


def _num(text):
    m = re.search(r'\d[\d,]*(?:\.\d+)?', str(text or ''))
    return float(m[0].replace(',', '')) if m else 0


def parse_gt3(path):
    out = []
    with open(path, encoding='utf-8', errors='replace', newline='') as f:
        for r in csv.DictReader(f):
            out.append(dict(label=r['label'], name=r['name'], maker='' if r['maker'] == '-' else r['maker'], year=int(_num(r['year'])),
                            hp=round(_num(r['power_ps'])), kg=round(_num(r['weight_kg'])), drive='AWD' if r['drive'] == '4WD' else r['drive'],
                            wheelbase=round(_num(r.get('wheelbase_mm'))), turbo='TURBO' in (r.get('aspiration') or '')))
    return out


def parse_gt4(text):
    out = []
    for line in text.splitlines():
        m = re.match(r'(\S+)\s+(.+?)\s{2,}(.+?)\s+(\d{4})\s+(\d+) HP\s+(\d+) kg\s+(\S+)', line)
        if m:
            drive = {'4WD': 'AWD', '--': ''}.get(m[7], m[7])
            out.append(dict(label=m[1], maker=m[2].strip(), name=m[3].strip(), year=int(m[4]), hp=round(int(m[5]) * 1.0139), kg=int(m[6]),
                            drive=drive, wheelbase=0, turbo=None))
    return out


def cars(game, s):
    tool, iso = (s['gt3tool'], s['iso3']) if game == 'gt3r' else (s['gt4tool'], s['iso4'])
    for f, what in ((tool, 'tool'), (iso, 'disc image')):
        if not f or not Path(f).is_file():
            raise DonorError(f'The {"GT3" if game == "gt3r" else "GT4"} {what} is not set. Choose it in Settings, or type the donor\'s label yourself.')
    key = (game, tool, iso, Path(iso).stat().st_mtime)
    if key not in _cache:
        if game == 'gt3r':
            with tempfile.TemporaryDirectory(prefix='carmaker-') as d:
                _run([tool, 'db', iso, d])
                f = Path(d) / 'cars.csv'
                if not f.is_file():
                    raise DonorError('This gt3tool did not list the cars. Use a newer build of GT3 Revisited.')
                found = parse_gt3(f)
                _sounds[key] = parse_engines(Path(d) / 'engines.csv')
        else:
            found = parse_gt4(_run([tool, 'cardb', iso, 'list']))
        if not found:
            raise DonorError('No cars were found on this disc.')
        _cache[key] = found
    return _cache[key]


def parse_engines(path):
    """{car: number of its engine sound} from gt3tool's engines.csv."""
    out = {}
    try:
        with open(path, encoding='utf-8', errors='replace', newline='') as f:
            for r in csv.DictReader(f):
                if _num(r.get('sound_id')):
                    out.setdefault(r['car'], int(_num(r['sound_id'])))
    except (OSError, KeyError):
        pass
    return out


def sound(game, s, label, wav):
    """A disc car's engine sound: its number, and a run through the revs written to wav."""
    car = next((c for c in cars(game, s) if c['label'] == label), None)
    if not car:
        raise DonorError(f'{label} is not on this disc.')
    if game == 'gt3r':
        tool, iso = s['gt3tool'], s['iso3']
        n = _sounds.get((game, tool, iso, Path(iso).stat().st_mtime), {}).get(label)
        if not n:
            raise DonorError('The number of this car\'s sound was not found. Choose another car.')
        _run([tool, 'engine-wav', iso, n, 0, wav])
        return dict(id=n, turbo=car['turbo'])
    text = _run([s['gt4tool'], 'sound', s['iso4'], 'car', label, wav])
    m = re.search(r'engine sound (\d+), (normal|turbo)', text)
    if not m:
        raise DonorError('The number of this car\'s sound was not found. Choose another car.')
    return dict(id=int(m[1]), turbo=m[2] == 'turbo')


def distance(car, want):
    """How unlike the wanted car a donor is. A donor lends its suspension, sound and whatever was left out, so the driven
    wheels count most, then power and weight, then size, age and maker."""
    d = 0.0
    if want.get('drive'):
        d += 0 if car['drive'] == want['drive'] else (1.2 if {car['drive'], want['drive']} == {'MR', 'RR'} else 3) if car['drive'] else 1.5
    for key, weight in (('hp', 2.0), ('kg', 2.5), ('wheelbase', 4.0)):
        if want.get(key):
            d += weight * min(1.0, abs(car[key] - want[key]) / want[key]) if car[key] else weight * 0.35
    if want.get('year'):
        d += min(1.0, abs(car['year'] - want['year']) / 25) if car['year'] else 0.6
    if want.get('turbo') is not None and car['turbo'] is not None:
        d += 0.5 * (car['turbo'] != want['turbo'])
    if want.get('maker') and car['maker'].lower()[:5] == want['maker'].lower()[:5]:
        d -= 0.4
    return d


def ranked(game, s, want):
    return sorted(cars(game, s), key=lambda c: (distance(c, want), c['name']))
