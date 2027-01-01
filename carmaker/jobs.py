"""The long steps, run one at a time in the background: read the model, convert it, build the mods."""
import json
import math
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import threading
import tomllib
from pathlib import Path

from . import project as pj
from . import lampfit, looks, settings, site
from . import sounds as snd

FROZEN = getattr(sys, 'frozen', False)
ROOT = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent.parent))
CARKIT = ROOT / 'carkit' / 'carkit.py'
VIEW = ROOT / 'carmaker' / 'blender' / 'export_view.py'
WHEELS = ROOT / 'carmaker' / 'blender' / 'own_wheels.py'


class Failed(Exception):
    pass


def end_session(leader):
    """End a step and all it started. carkit runs Blender under "timeout", which leaves the step's process group, so on
    Linux every process of the step's session is looked up; the step was started as the leader of its own."""
    for _ in range(3):      # again, for one that was just being started
        for f in Path('/proc').glob('[0-9]*/stat'):
            try:
                if int(f.read_text().rsplit(')', 1)[1].split()[3]) == leader:
                    os.kill(int(f.parent.name), signal.SIGKILL)
            except (OSError, ValueError, IndexError):
                continue
    try:
        os.killpg(leader, signal.SIGKILL)
    except OSError:
        pass


def end_tree(pid):
    if os.name == 'nt':     # Blender and the tools are children of carkit: end the whole tree
        subprocess.run(['taskkill', '/T', '/F', '/PID', str(pid)], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    else:
        end_session(pid)


def nice():
    return ['nice', '-n', '19', 'ionice', '-c', '3'] if sys.platform.startswith('linux') and shutil.which('nice') and shutil.which('ionice') else []


def _gt3(course, yaw):
    return {'GT3R_RACE': f'course={course},car=CAR,cam=4,oyaw={yaw},opitch=0.12,odist=5.5,hud=0,paint=0', 'GT3R_SHOT_FRAME': '200'}, []


def _gt4(course, eye, *more):
    return {'GT4R_RACE': f'course={course},car=CAR,cars=1,paint=0,view=chase,start=none,hud=0,eye={eye}'}, list(more) or ['--shot-frame', '120']


# (name, environment, more arguments): the car at a standstill on the start line, by day and at night
SHOTS = {'gt3r': [('day-front', *_gt3('trialmt', 5.74)), ('day-rear', *_gt3('trialmt', 2.6)), ('night-front', *_gt3('route5', 2.6)), ('night-rear', *_gt3('route5', 5.74))],
         'gt4r': [('day-front', *_gt4('tsukuba', '-153.6:11.3:-178.2:-156.6:10.75:-175.4')), ('day-rear', *_gt4('tsukuba', '-161.6:11.3:-172.4:-158.2:10.75:-175.4')),
                  ('night-front', *_gt4('route5', '-243.6:1.1:-3.6:-237.9:0.5:-1.2')),
                  ('night-rear', *_gt4('route5', '-232.0:1.3:0.8:-237.9:0.6:-1.2', '--keys', 'wait60,brake=1', '--shot-frame', '200'))]}


def sort_lamps(lamps):
    """Many models give the lamps at both ends one material, and carkit then calls them all headlamps: one that sits at the
    back of the car is a rear lamp, and is left out when a rear lamp is there already."""
    out = [x for x in lamps if x['kind'] != 'head' or 'raw' in x or x['at'][0][2] >= 0]
    for x in lamps:
        if x in out:
            continue
        near = [y for y in out if y['kind'] in ('rear', 'tail', 'brake') and 'at' in y and math.dist(y['at'][0], x['at'][0]) < 0.25]
        if not near:
            out.append(pj.clean_lamp({**{k: v for k, v in x.items() if k not in ('color', 'power', 'scale')}, 'kind': 'rear'}))
    return out


class Job:
    def __init__(self, kind, project, args=None):
        self.kind, self.project, self.args = kind, project, args or {}
        self.lines, self.step, self.state, self.error = [], '', 'running', ''
        self.proc, self.stopped = None, False
        self.lock = threading.Lock()
        self.thread = threading.Thread(target=self._work, daemon=True)

    def start(self):
        self.thread.start()
        return self

    def stop(self):
        with self.lock:
            self.stopped = True
            p = self.proc
        if p and p.poll() is None:
            try:
                end_tree(p.pid)
            except OSError:
                pass

    def view(self, since=0):
        return dict(kind=self.kind, step=self.step, state=self.state, error=self.error, lines=self.lines[since:], next=len(self.lines))

    def _work(self):
        try:
            getattr(self, 'do_' + self.kind)()
            self.state = 'done'
        except (Failed, pj.ProjectError) as e:
            self.error = str(e); self.state = 'stopped' if self.stopped else 'failed'
        except Exception as e:      # a fault of the app itself: show it, and keep the app running
            self.error = f'{type(e).__name__}: {e}'; self.state = 'stopped' if self.stopped else 'failed'

    # ------------------------------------------------------------------ running things
    def run(self, cmd, step, must=True, env=None, seconds=None):
        self.step = step
        self.lines.append(f'== {step}')
        kw = dict(creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS) if os.name == 'nt' else dict(start_new_session=True)
        with self.lock:
            if self.stopped:
                raise Failed('Stopped.')
            try:
                self.proc = subprocess.Popen([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                             env={**settings.environment(settings.load()), **(env or {})}, cwd=self.project.dir, encoding='utf-8', errors='replace', **kw)
            except OSError as e:
                raise Failed(f'{Path(str(cmd[0])).name} could not be started: {e}') from e
        proc = self.proc
        late = threading.Timer(seconds, lambda: end_tree(proc.pid)) if seconds else None
        if late:
            late.daemon = True; late.start()
        out = []
        for line in self.proc.stdout:
            line = line.rstrip()
            out.append(line); self.lines.append(line)
        code = self.proc.wait()
        if late:
            late.cancel()
        if self.stopped:
            raise Failed('Stopped.')
        if code and must:
            told = [x for x in out if x.startswith('carkit:') and 'running' not in x]
            raise Failed(told[-1][7:].strip() if told else f'"{step}" did not finish (code {code}). The messages say why.')
        return code, out

    def carkit(self, command, step, *args, must=True):
        first = [sys.executable, '--carkit'] if FROZEN else [sys.executable, '-P', CARKIT]
        return self.run([*first, command, *args, self.project.dir], step, must)

    # ------------------------------------------------------------------ the steps
    def do_read(self):
        p = self.project
        p.save()
        self.carkit('inspect', 'Reading the model')
        p.plan_splits({}, fresh=True)
        self.view3d('1' if p.app['made_here'] else '0', 'Making the 3D view')
        lost = p.take_splits()
        p.after_import()
        if lost:
            self.lines.append('These wheels could not be cut again: ' + ', '.join(lost))

    def do_split(self):
        p = self.project
        cuts, undo = self.args.get('cuts') or {}, self.args.get('undo') or []
        if (p.doc['source'].get('up') or 'z').lstrip('+') != 'z':
            raise Failed('Wheels can only be cut on a car that stands on its wheels in its own file.')
        p.plan_splits(cuts, undo)
        self.view3d('0', 'Cutting the tyres from the rims')
        failed = [x for x in p.after_split() if x in cuts]
        if failed:
            raise Failed(f'No tyre could be told apart in {", ".join(failed)}. Try setting where the tyre begins, or choose only wheels.')

    def do_wheel(self):
        """A wheel model of the person's own: read it, and make the rim that goes on the car."""
        p = self.project
        want = p.plan_wheel(self.args)
        code, out = self.blender(WHEELS, 'Reading the wheel model', 'take', must=False)
        if code:
            told = [x[12:] for x in out if x.startswith('own wheels: ')]
            raise Failed((told[-1][:1].upper() + told[-1][1:]) if told else 'The wheel model could not be read. The messages say why.')
        p.take_wheel(want)

    def do_sounds(self):
        """The loops -> the games' banks, and a run through the revs to listen to."""
        p, s = self.project, self.project.app['sounds']
        if p.sound_problem():
            raise Failed(p.sound_problem())
        d = p.dir / 'work/sounds'
        shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
        loops = {k: {str(r['rpm']): str(p.dir / r['file']) for r in s[k]} for k in snd.LOOPS if s.get(k)}
        if loops:
            (d / 'job.json').write_text(json.dumps(dict(out=str(d), fade=s.get('fade', 40), loops=loops)), encoding='utf-8')
            first = [sys.executable] if FROZEN else [sys.executable, ROOT / 'car-mod-maker.py']
            _, out = self.run([*nice(), *first, '--sounds', d / 'job.json'], 'Making the engine sounds', must=False)
            if not all((d / f'{k}.wav').is_file() for k in loops):
                told = [x[7:] for x in out if x.startswith('error: ')]
                raise Failed(told[-1] if told else 'The sounds could not be made. The messages say why.')
        (d / 'key').write_text(snd.key(s, p.dir))

    def packed(self):
        p = self.project
        if any(p.app['sounds'].get(k) for k in (*snd.LOOPS, *snd.EFFECTS)):
            snd.pack(p)
        if p.app['liveries']:
            self.do_textures()
            lost = looks.add_liveries(p)
            if lost:
                raise Failed(' '.join(lost))
        if p.app['kits']:
            try:
                looks.add_kits(p, [(pj.Project(k['dir']), k['name']) for k in p.app['kits']])
            except ValueError as e:
                raise Failed(f'The kits do not go together: {e}.') from e
        if p.app['liveries'] or p.app['kits']:
            looks.zip_again(p)

    def do_textures(self):
        """The car's textures as pictures to paint on. gt3tool reads them from the packed GT3 mod."""
        p, s = self.project, settings.load()
        missing = settings.problems(s)
        if 'gt3tool' in missing or 'iso3' in missing or not s['gt3tool'] or not s['iso3']:
            raise Failed('Liveries need the GT3 tool and the GT3 disc. Choose them in Settings.')
        if not (p.dir / 'gt3r' / p.doc['project']['mod']).is_dir():
            raise Failed('Make the mods once first. Then the app can show the textures.')
        d = p.dir / 'work/livery-template'
        shutil.rmtree(d, ignore_errors=True)
        code, out = self.run([*nice(), s['gt3tool'], 'livery-template', s['iso3'], 'mod:' + p.doc['project']['label'], d, '--scale=1', f'--mods={p.dir / "gt3r"}'],
                             'Reading the textures of the car', must=False)
        if code or not looks.template(p):
            raise Failed('The textures could not be read. The messages say why.')

    def make_kits(self):
        """Every body kit that is not made yet, one after another."""
        main = self.project
        for k in main.app['kits']:
            kit = pj.Project(k['dir'])
            if not kit.built():
                self.lines.append(f'== Body kit: {k["name"]}')
                self.project = kit
                try:
                    self.do_build()
                except Failed as e:
                    raise Failed(f'{k["name"]}: {e}') from e
                finally:
                    self.project = main

    def view3d(self, split, step):
        self.blender(VIEW, step, split)

    def blender(self, script, step, *args, must=True):
        return self.run([*nice(), settings.load()['blender'], '-b', '--factory-startup', '--python-exit-code', '1', '-t', '4', '--python', script, '--',
                         self.project.dir / 'work', *args], step, must)

    def do_convert(self):
        p = self.project
        self._ready(p, ('parts', 'materials'), wheelbase=True)
        if any('pictured' not in m for m in (p.inspection or {}).get('materials', {}).values()):
            self.view3d('0', 'Looking at the materials')        # a car read by version 0.1.1 or older
            p.look_again()
        p.save()
        key = p.shape_key()
        if p.plan_wheels():
            self.blender(WHEELS, 'Putting the wheels on', 'put')
            p.app['wheels_put'] = bool(p.app['axles'] or p.app['wheel'])
            p.save()
        self.carkit('prepare', 'Converting the body and the rim')
        p.app['converted_with'] = key
        if p.app['made_here'] and p.app['lamps'] is None:
            p.app['lamps'] = self.suggest()
        p.save()

    def suggest(self):
        """carkit's lamp suggestions, as the app's own lamps."""
        _, out = self.carkit('lamps', 'Looking for the lamps', must=False)
        text = '\n'.join(out)
        at = text.find('[[lamps.')
        try:
            found = sort_lamps([pj.clean_lamp(x) for x in pj.lamps_from_toml(tomllib.loads(text[at:]).get('lamps', {}))]) if at >= 0 else []
        except (tomllib.TOMLDecodeError, pj.ProjectError):
            self.lines.append('The lamp suggestions could not be read: place the lamps by hand.')
            return []
        try:
            files = json.loads((self.project.dir / 'work/conversion.json').read_text(encoding='utf-8'))['files']
            return lampfit.fit(found, lampfit.surfaces(self.project.dir / 'work' / files['day'])) if found else []
        except (OSError, ValueError, LookupError, TypeError, struct.error) as e:
            self.lines.append(f'The lamps could not be brought to their glass ({e}): move them by hand.')
            return found

    def do_lamps(self):
        if not self.project.converted():
            raise Failed('Convert the body first.')
        self.project.app['lamps'] = self.suggest()
        self.project.save()

    def do_build(self):
        p = self.project
        self._ready(p, ('parts', 'materials', 'details', 'extras', 'looks'))
        self.make_kits()
        if p.app['sounds'] and p.sounds_made() is False:
            self.do_sounds()
        c = p.converted()
        if not c or not c['fresh']:
            self.do_convert()
        p.save()
        (p.dir / 'work/result.json').unlink(missing_ok=True)
        self.carkit('pictures', 'Taking the dealer pictures (a few minutes)')
        self.carkit('package', 'Packing the mods')
        self.packed()
        doc = p.car_toml()
        notes = []
        if p.app['made_here'] and doc.get('engine'):
            code, out = self.carkit('curve', 'Working out the torque curve', '--write', must=False)
            if code:
                p.save()
                notes.append("The torque curve could not be made, so the donor's engine is used. The messages say why.")
            else:
                new = tomllib.loads((p.dir / 'car.toml').read_text(encoding='utf-8'))
                p.doc['powertrain'] = {**p.doc.get('powertrain', {}), **new.get('powertrain', {})}
                p.doc['body'].update({k: new['body'][k] for k in ('cd', 'frontal_area_m2') if k in new.get('body', {})})
                p.app['curve_here'] = True
                notes += [x.split(':', 1)[1].strip() for x in out if re.match(r'carkit curve: (NOTE|gt3|gt4|no gear|even at|still faster)', x)]
                p.save()
                self.carkit('package', 'Packing the mods again with the new engine')
                self.packed()
        code, out = self.carkit('check', 'Checking both mods with the game tools', must=False)
        ok = any(x.strip() == 'carkit check: OK' for x in out)
        skipped = [x.split('carkit check: ', 1)[1] for x in out if x.startswith('carkit check: skipped')]
        (p.dir / 'work/result.json').write_text(json.dumps(dict(
            ok=ok, skipped=skipped, notes=notes, check=out[-60:],
            warnings=[x.strip() for x in out if re.search(r'\bwarn|\berror|not loaded|\bfail', x, re.I)][:20]), indent=1), encoding='utf-8')
        (p.dir / 'work/built.json').write_text(json.dumps(dict(key=looks.built_key(p))), encoding='utf-8')
        self.step = 'Finished'
        if not p.app['kit_of']:
            self.share(p.zips())

    # ------------------------------------------------------------------ a finished mod (finished.py): self.project is it
    def _tell(self, what):
        def tell(name):
            self.step = f'{what}: {name}'
            self.lines.append(f'== {self.step}')
        return tell

    def share(self, files):
        try:
            where = settings.share(files)
        except OSError as e:
            raise Failed(f'The mod is made, but could not be copied to the phone\'s Download folder: {e.strerror or e}. Is its storage full, or is Termux not allowed to use it?') from e
        if where:
            self.lines.append(f'Copied to {where}')

    def do_mod_read(self):
        self.project.read(self._tell('Reading the textures'), lambda: self.stopped)

    def do_mod_png(self):
        self.project.to_png(self._tell('Converting the textures'), lambda: self.stopped)

    def do_mod_take(self):
        q = self.args
        said = self.project.take(q.get('car'), q.get('cars') or [], bool(q.get('other')), settings.load()['author'], self._tell('Taking the livery'), lambda: self.stopped)
        self.lines += said
        if said:
            raise Failed(' '.join(said))

    def do_mod_build(self):
        self.step = 'Packing the mod'
        made = self.project.build()
        self.lines.append(f'Made {made.name}')
        self.share([made])

    def do_shots(self):
        """Pictures from the games themselves, with a mods folder of their own: the person's games are left alone."""
        p, s = self.project, settings.load()
        missing = settings.problems(s)
        todo = [(g, iso) for g, iso in (('gt3r', 'iso3'), ('gt4r', 'iso4')) if g not in missing and iso not in missing]
        if not todo:
            raise Failed('Choose the games and the discs in Settings first.')
        if not p.zips():
            raise Failed('Make the mods first.')
        label, failed = p.doc['project']['label'], []
        for game, iso in todo:
            data = p.dir / 'work/shots' / game
            shutil.rmtree(data, ignore_errors=True)
            shutil.copytree(p.dir / game, data / 'mods')
            (data / 'config.ini').write_text(f'[game]\ndisc = {s[iso]}\n', encoding='utf-8')
            for i, (name, env, more) in enumerate(SHOTS[game]):
                out = p.dir / 'previews' / f'{game}-{i + 1}-{name}.png'
                out.unlink(missing_ok=True)
                env = {**{k: v.replace('CAR', label) for k, v in env.items()}, f'{game.upper()}_DATA_DIR': str(data), 'SDL_AUDIODRIVER': 'dummy'}
                _, told = self.run([*nice(), s[game], s[iso], '--screen', 'race', *more, '--shot', out], f'Taking {"GT3" if game == "gt3r" else "GT4"} picture {i + 1} of {len(SHOTS[game])}',
                         must=False, env=env, seconds=120)
                if any('Not opened:' in x for x in told):       # the picture would show the game asking for a disc
                    out.unlink(missing_ok=True)
                    raise Failed(f'{"GT3" if game == "gt3r" else "GT4"} did not open the disc chosen in Settings.'
                                 + (' GT4 R-Spec needs a Spec II disc, GT4 Revisited the original.' if game == 'gt4r' else ''))
                if not out.is_file():
                    failed.append(out.stem)
            shutil.rmtree(data, ignore_errors=True)
        if failed:
            raise Failed('These pictures were not made: ' + ', '.join(failed) + '. The messages say why.')

    def do_upload(self):
        p, q = self.project, self.args
        m = {k: str(q.get(k) or '').strip() for k in ('name', 'slug', 'version', 'description', 'changes', 'licence')}
        zips = {z.stem[-4:].lower(): z for z in p.zips()}
        games = [g for g in ('gt3r', 'gt4r') if g in (q.get('games') or [])]
        if not games or any(g not in zips for g in games):
            raise Failed('Choose a finished mod to upload.')
        if q.get('allowed') is not True:
            raise Failed("Confirm first that you may share this car's model.")
        known = p.pictures()
        done = p._json('work/uploads.json') or {}
        try:
            site.check(m)
            for g in games:
                name = 'GT3' if g == 'gt3r' else 'GT4'
                self.lines.append(f'== Uploading the {name} mod')

                def told(share, name=name):
                    self.step = f'Uploading the {name} mod: {share * 100:.0f} %' if share < 1 else f'The site is checking the {name} mod'
                told(0)
                pics = [known[x] for x in q.get('pictures', []) if x in known and (x.startswith(g) or x.startswith('dealer-' + g))]
                done[g] = {**site.upload(g, zips[g], pics, m, told, lambda: self.stopped), 'version': m['version']}
                self.lines.append(f'{name}: {done[g]["address"]} ({done[g]["state"]})')
                (p.dir / 'work/uploads.json').write_text(json.dumps(done, indent=1), encoding='utf-8')
        except site.SiteError as e:
            raise Failed(str(e)) from e

    def _ready(self, p, steps, wheelbase=False):
        todo = p.todo()
        stop = [t for s in steps for must, t in todo[s] if must]
        if wheelbase and not p.doc['source'].get('wheelbase_m'):
            stop.append("Fill in the real car's wheelbase first.")
        if stop:
            raise Failed(' '.join(dict.fromkeys(stop)))
