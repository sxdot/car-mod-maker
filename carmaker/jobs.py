"""The long steps, run one at a time in the background: read the model, convert it, build the mods."""
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import tomllib
from pathlib import Path

from . import project as pj
from . import settings

FROZEN = getattr(sys, 'frozen', False)
ROOT = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent.parent))
CARKIT = ROOT / 'carkit' / 'carkit.py'
VIEW = ROOT / 'carmaker' / 'blender' / 'export_view.py'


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
    def __init__(self, kind, project):
        self.kind, self.project = kind, project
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
                if os.name == 'nt':     # Blender and the tools are children of carkit: end the whole tree
                    subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
                else:
                    end_session(p.pid)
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
    def run(self, cmd, step, must=True):
        self.step = step
        self.lines.append(f'== {step}')
        kw = dict(creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS) if os.name == 'nt' else dict(start_new_session=True)
        with self.lock:
            if self.stopped:
                raise Failed('Stopped.')
            try:
                self.proc = subprocess.Popen([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                             env=settings.environment(settings.load()), cwd=self.project.dir, encoding='utf-8', errors='replace', **kw)
            except OSError as e:
                raise Failed(f'{Path(str(cmd[0])).name} could not be started: {e}') from e
        out = []
        for line in self.proc.stdout:
            line = line.rstrip()
            out.append(line); self.lines.append(line)
        code = self.proc.wait()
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
        blender = settings.load()['blender']
        nice = ['nice', '-n', '19', 'ionice', '-c', '3'] if sys.platform.startswith('linux') and shutil.which('nice') and shutil.which('ionice') else []
        self.run([*nice, blender, '-b', '--factory-startup', '--python-exit-code', '1', '-t', '4', '--python', VIEW, '--', p.dir / 'work',
                  '1' if p.app['made_here'] else '0'], 'Making the 3D view')
        p.after_import()

    def do_convert(self):
        p = self.project
        self._ready(p, ('parts', 'materials'), wheelbase=True)
        p.save()
        key = p.shape_key()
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
            return sort_lamps([pj.clean_lamp(x) for x in pj.lamps_from_toml(tomllib.loads(text[at:]).get('lamps', {}))]) if at >= 0 else []
        except (tomllib.TOMLDecodeError, pj.ProjectError):
            self.lines.append('The lamp suggestions could not be read: place the lamps by hand.')
            return []

    def do_lamps(self):
        if not self.project.converted():
            raise Failed('Convert the body first.')
        self.project.app['lamps'] = self.suggest()
        self.project.save()

    def do_build(self):
        p = self.project
        self._ready(p, ('parts', 'materials', 'details'))
        c = p.converted()
        if not c or not c['fresh']:
            self.do_convert()
        p.save()
        (p.dir / 'work/result.json').unlink(missing_ok=True)
        self.carkit('pictures', 'Taking the dealer pictures (a few minutes)')
        self.carkit('package', 'Packing the mods')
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
        code, out = self.carkit('check', 'Checking both mods with the game tools', must=False)
        ok = any(x.strip() == 'carkit check: OK' for x in out)
        skipped = [x.split('carkit check: ', 1)[1] for x in out if x.startswith('carkit check: skipped')]
        (p.dir / 'work/result.json').write_text(json.dumps(dict(
            ok=ok, skipped=skipped, notes=notes, check=out[-60:],
            warnings=[x.strip() for x in out if re.search(r'\bwarn|\berror|not loaded|\bfail', x, re.I)][:20]), indent=1), encoding='utf-8')
        self.step = 'Finished'

    def _ready(self, p, steps, wheelbase=False):
        todo = p.todo()
        stop = [t for s in steps for must, t in todo[s] if must]
        if wheelbase and not p.doc['source'].get('wheelbase_m'):
            stop.append("Fill in the real car's wheelbase first.")
        if stop:
            raise Failed(' '.join(dict.fromkeys(stop)))
