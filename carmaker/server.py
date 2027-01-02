"""The app's own web server. It listens on this computer only, and answers only pages that know this run's key."""
import hmac
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import __version__, curves, donors, finished, jobs, looks, settings, site
from . import project as pj

WEB = jobs.ROOT / 'carmaker' / 'web'
TYPES = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.png': 'image/png',
         '.glb': 'model/gltf-binary', '.svg': 'image/svg+xml', '.wav': 'audio/wav'}


class App:
    def __init__(self):
        self.key = secrets.token_urlsafe(24)
        self.seen = threading.Event()       # a browser has asked for the page
        self.project, self.mod, self.job = None, None, None      # mod: a finished mod that gets liveries, in place of a project
        self.lock = threading.RLock()

    def busy(self):
        return self.job is not None and self.job.state == 'running'

    def opened(self, p):
        if not p.app['made_here'] and p.app['converted_with'] is None and (p.dir / 'work/conversion.json').is_file():
            p.app['converted_with'] = p.shape_key()
        self.project, self.mod, self.job = p, None, None
        self.remember(p)

    def remember(self, p):
        s = settings.load()
        settings.save({'recent': [str(p.dir)] + [r for r in s['recent'] if r != str(p.dir)][:9]})

    # ------------------------------------------------------------------ calls: name -> what it does
    def state(self, _):
        s = settings.load()
        recent = [dict(path=r, name=Path(r).name) for r in s['recent'] if is_project(Path(r))]
        return dict(version=__version__, phone=settings.android(), settings=s, problems=settings.problems(s), recent=recent, countries=list(pj.COUNTRIES),
                    project=self.project.view() if self.project else None, mod=self.mod.view() if self.mod else None, job=self.job.view(len(self.job.lines)) if self.job else None)

    def settings(self, q):
        s = settings.save(q)
        return dict(settings=s, problems=settings.problems(s))

    def browse(self, q):
        phone = settings.phone_folder()
        home = phone / 'Download' if phone and (phone / 'Download').is_dir() else phone or Path.home()
        at = Path(q.get('path') or home).expanduser()
        if at.is_file():
            at = at.parent
        if not at.is_dir():
            at = home
        at = at.resolve()
        want = q.get('types')
        rows = []
        try:
            for f in at.iterdir():
                try:
                    if f.name.startswith('.') or f.name.startswith('$'):
                        continue
                    if f.is_dir():
                        rows.append(dict(name=f.name, dir=True, project=is_project(f)))
                    elif want != 'dir' and (not want or f.suffix.lower() in want):
                        rows.append(dict(name=f.name, dir=False, size=f.stat().st_size))
                except OSError:
                    continue
        except OSError as e:
            raise pj.ProjectError(f'{at} cannot be opened: {e.strerror}') from e
        rows.sort(key=lambda r: (not r['dir'], r['name'].lower()))
        drives = [f'{c}:\\' for c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ' if Path(f'{c}:\\').exists()] if os.name == 'nt' else []
        return dict(path=str(at), parent=str(at.parent) if at.parent != at else None, rows=rows, sep=os.sep, drives=drives, home=str(home), termux=str(Path.home()) if phone else None)

    def new(self, q):
        self._idle()
        s = settings.load()
        title = str(q.get('title', ''))
        folder = Path(s['projects']).expanduser() / (re.sub(r'[^A-Za-z0-9.]+', '-', pj.ascii_name(title)).strip('-.') or 'Car')
        self.opened(pj.Project.create(folder, q.get('source', ''), title, s['author']))
        self.job = jobs.Job('read', self.project).start()
        return self.state(None)

    def open(self, q):
        self._idle()
        path = Path(str(q.get('path', ''))).expanduser()
        if (path / finished.FILE).is_file():
            self.project, self.mod, self.job = None, finished.Finished(path), None
            self.remember(self.mod)
        else:
            self.opened(pj.Project(path))
        return self.state(None)

    def import_mod(self, q):
        """A finished car mod, its ZIP or its folder, to add liveries to."""
        self._idle()
        mod = finished.Finished.create(settings.load()['projects'], q.get('source', ''))
        self.project, self.mod = None, mod
        self.remember(mod)
        self.job = jobs.Job('mod_read', mod).start()
        return self.state(None)

    def mod_change(self, q):
        self._idle()
        self._open_mod().change(q, settings.load()['author'])
        return self.mod.view()

    def mod_others(self, q):
        self._idle()
        return dict(cars=self._open_mod().others(q.get('path')))

    def _open_mod(self):
        if not self.mod:
            raise pj.ProjectError('No finished mod is open.')
        return self.mod

    def close(self, _):
        self._idle()
        self.project, self.mod, self.job = None, None, None
        return self.state(None)

    def change(self, q):
        self._idle()
        self._open().change(q)
        return self.project.view()

    def start(self, q):
        self._idle()
        if q.get('kind') in ('mod_read', 'mod_take', 'mod_png', 'mod_build'):
            self.job = jobs.Job(q['kind'], self._open_mod(), q.get('args')).start()
            return self.job.view()
        if q.get('kind') not in ('read', 'split', 'wheel', 'convert', 'lamps', 'sounds', 'textures', 'build', 'shots', 'upload'):
            raise pj.ProjectError('Unknown step.')
        if q['kind'] not in ('shots', 'upload', 'sounds', 'textures') and 'blender' in settings.problems(settings.load()):
            raise pj.ProjectError(settings.problems(settings.load())['blender'] + ' (Settings)')
        self.job = jobs.Job(q['kind'], self._open(), q.get('args')).start()
        return self.job.view()

    def progress(self, q):
        return self.job.view(int(q.get('since', 0))) if self.job else dict(state='none', lines=[], next=0)

    def stop(self, _):
        if self.job:
            self.job.stop()
        return {}

    def donors(self, q):
        if self.mod:
            x = self.mod.edit_view()['doc']; n = lambda v: v if isinstance(v, (int, float)) else None
            want = dict(drive=x['drivetrain'].get('drive'), hp=n(x['powertrain'].get('power_ps')), kg=n(x['body'].get('weight_kg')), year=n(x['car'].get('year')),
                        maker=x['car'].get('maker'), wheelbase=n(x['body'].get('wheelbase_mm')), turbo=None)
            return self._ranked(self.mod.app['game'], want)
        p = self._open()
        e, b, d = p.doc.get('engine', {}), p.doc['body'], p.doc.get('drivetrain', {})
        want = dict(drive=d.get('drive'), hp=e.get('power_ps'), kg=b.get('weight_kg'), year=p.doc['car'].get('year'),
                    maker=p.doc['maker'].get('name'), wheelbase=(p.doc['source'].get('wheelbase_m') or 0) * 1000,
                    turbo=e['shape'] != 'na' if e.get('shape') else None)
        return self._ranked('gt3r' if q.get('game') == 'gt3r' else 'gt4r', want)

    def _ranked(self, game, want):
        try:
            return dict(cars=donors.ranked(game, settings.load(), want))
        except donors.DonorError as x:
            raise pj.ProjectError(str(x)) from x

    def sounds(self, q):
        self._idle()
        self._open().change_sounds(q)
        return self.project.view()

    def sound_like(self, q):
        """Another disc car's engine sound for this car: listen to it, use it, or go back to the donor's."""
        if self.mod:
            return self._mod_sound(q)
        p, s = self._open(), settings.load()
        game = 'gt3r' if q.get('game') == 'gt3r' else 'gt4r'
        if not q.get('label'):
            self._idle()
            p.app['sound_like'].pop(game, None); p.save()
            return p.view()
        wav = p.dir / 'work/listen.wav'
        wav.parent.mkdir(exist_ok=True)
        try:
            got = donors.sound(game, s, str(q['label']), wav)
            if not q.get('use'):
                return got
            self._idle()
            row = dict(got, label=str(q['label']), name=pj.one_line(q.get('name') or q['label'])[:80], warn='')
            donor = p.doc.get(game, {}).get('car', {}).get('donor')
            try:
                other = donors.sound(game, s, donor, wav)['turbo'] if donor else None
            except donors.DonorError:
                other = None
            if None not in (other, row['turbo']) and other != row['turbo']:
                row['warn'] = f'This engine has {"a" if row["turbo"] else "no"} turbo, and the donor car has {"one" if other else "none"}. The exhaust may then stay silent: listen in the game, or choose another.'
            p.app['sound_like'][game] = row; p.save()
            return p.view()
        except donors.DonorError as x:
            raise pj.ProjectError(str(x)) from x

    def _mod_sound(self, q):
        m = self.mod
        wav = m.dir / 'work/listen.wav'
        wav.parent.mkdir(exist_ok=True)
        try:
            got = donors.sound(m.app['game'], settings.load(), str(q['label']), wav) if q.get('label') else dict(id=None)
        except donors.DonorError as x:
            raise pj.ProjectError(str(x)) from x
        if q.get('label') and not q.get('use'):
            return got
        self._idle()
        m.change({'edit': {'set': {'powertrain.sound_id': got['id']}}})
        return m.view()

    def looks(self, q):
        self._idle()
        p = self._open()
        if q.get('start_kit'):
            p.start_kit(q['start_kit'])
        else:
            p.change_looks(q)
        return p.view()

    def curve(self, q):
        return curves.look(self.mod.edit_view()['doc'] if self.mod else self._open().doc, q)

    def account(self, q):
        """Who is signed in to gtmods.site; signs in or out when asked."""
        try:
            if q.get('leave'):
                site.logout()
                return dict(user=None)
            if q.get('password'):
                return dict(user=site.login(str(q.get('name', '')).strip(), str(q['password'])))
            return dict(user=site.user())
        except site.SiteError as e:
            raise pj.ProjectError(str(e)) from e

    def show(self, q):
        """Open the finished ZIPs' folder, or the project's, in the file manager."""
        if self.mod:
            d = self.mod.dir / ('dist' if q.get('what') == 'dist' else Path('work/textures') / (q.get('car') if q.get('car') in self.mod.cars else ''))
        else:
            d = self._open().dir / {'dist': 'dist', 'textures': 'work/livery-template'}.get(q.get('what'), '.')
        if settings.android():
            return dict(said='Your finished mods are in the phone\'s Download folder, in CarModMaker.' if q.get('what') == 'dist' and settings.phone_folder() else f'The folder is {d}')
        if os.name == 'nt':
            os.startfile(d)
        else:
            subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', str(d)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=settings.own_libraries_only(dict(os.environ)))
        return {}

    def quit(self, _):
        if self.job:
            self.job.stop()
        threading.Timer(0.3, self.server.shutdown).start()
        return {}

    def _open(self):
        if not self.project:
            raise pj.ProjectError('No car is open.')
        return self.project

    def _idle(self):
        if self.busy():
            raise pj.ProjectError('Wait for the running step to finish, or stop it first.')


CALLS = ('state', 'settings', 'browse', 'new', 'import_mod', 'mod_change', 'mod_others', 'open', 'close', 'change', 'start', 'progress', 'stop', 'donors', 'account', 'sounds', 'sound_like', 'looks', 'curve', 'show', 'quit')
FILES = {'view': 'work/view.glb', 'body': None, 'rim': None, 'wheel': 'work/wheel.glb', 'sheet': 'work/pictures/sheet.png', 'listen': 'work/listen.wav'}


def is_project(folder):
    return any((folder / f).is_file() for f in ('car.toml', finished.FILE))


def handler(app):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def log_message(self, *a):
            pass

        def _send(self, code, body, kind='application/json', *, livery=False):
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
            self.send_response(code)
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            policy = "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; connect-src 'self' blob:; frame-ancestors 'none'"
            if livery:
                # Only the dedicated editor page may be framed by this very same origin.
                policy = policy.replace("frame-ancestors 'none'", "frame-ancestors 'self'").replace("connect-src 'self' blob:", "connect-src 'self' blob: data:").replace("default-src 'self';", "default-src 'self'; worker-src 'self' blob:; script-src 'self' 'wasm-unsafe-eval';")
            self.send_header('Content-Security-Policy', policy)
            self.end_headers()
            self.wfile.write(body)

        def _ours(self):
            # another site's page can reach this port, even under a name of its own: only our own address counts
            return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}')

        def _key(self, given):
            return hmac.compare_digest((given or '').encode(), app.key.encode())

        def do_GET(self):
            u = urlparse(self.path)
            if not self._ours():
                return self._send(403, {'error': 'not allowed'})
            if u.path.startswith('/file/'):
                if not self._key(parse_qs(u.query).get('key', [''])[0]):
                    return self._send(403, {'error': 'not allowed'})
                return self._file(unquote(u.path[6:]))
            name = 'index.html' if u.path == '/' else u.path[1:]
            if name not in {f.name for f in WEB.iterdir()}:
                return self._send(404, {'error': 'not found'})
            app.seen.set()
            self._send(200, (WEB / name).read_bytes(), TYPES.get(Path(name).suffix, 'application/octet-stream'), livery=name == 'livery.html')

        def _file(self, what):
            p = app.project
            if what == 'livery-source':
                # Read-only handoff of an exact GLB; never accept a client filesystem path.
                limit = 160 * 1024 * 1024
                try:
                    with app.lock:
                        f, directory = None, None
                        if app.mod:
                            directory = app.mod.dir
                            f = app.mod.file('view')
                        elif p:
                            directory = p.dir
                            original = (p.dir / p.doc['source']['file']).resolve()
                            if original.is_relative_to(p.dir.resolve()) and original.suffix.lower() == '.glb' and original.is_file():
                                f = original
                            else:
                                f = p.dir / 'work/view.glb'
                        f = f.resolve() if f else None
                        if not f or not directory or not f.is_relative_to(directory.resolve()) or not f.is_file() or f.suffix.lower() != '.glb':
                            return self._send(404, {'error': 'Open an imported car in Mod Maker first, or import a GLB directly.'})
                        if f.stat().st_size > limit:
                            return self._send(413, {'error': 'GLB exceeds the editor 160 MiB limit.'})
                        with f.open('rb') as source:
                            data = source.read(limit + 1)
                    if len(data) > limit:
                        return self._send(413, {'error': 'GLB exceeds the editor 160 MiB limit.'})
                    if data[:4] != b'glTF':
                        return self._send(400, {'error': 'The selected source is not a GLB.'})
                except (OSError, RuntimeError, KeyError, ValueError):
                    return self._send(404, {'error': 'The selected GLB could not be read.'})
                return self._send(200, data, 'model/gltf-binary')
            kind, _, rest = what.partition('/')
            if app.mod and kind in ('mod-texture', 'mod-livery') and rest.count('/') == 1:
                f = (app.mod.texture if kind == 'mod-texture' else app.mod.taken_picture)(*rest.split('/'))
                if f:
                    return self._send(200, f.read_bytes(), {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.bmp': 'image/bmp'}.get(f.suffix, 'application/octet-stream'))
            if app.mod and what in ('view', 'body', 'picture', 'thumb', 'logo'):
                f = app.mod.file(what)
                return self._send(200, f.read_bytes(), TYPES.get(f.suffix.lower(), 'image/jpeg')) if f else self._send(404, {'error': 'not there'})
            if app.mod and what == 'listen' and (app.mod.dir / 'work/listen.wav').is_file():
                return self._send(200, (app.mod.dir / 'work/listen.wav').read_bytes(), 'audio/wav')
            if p and what in p.pictures():
                return self._send(200, p.pictures()[what].read_bytes(), 'image/png')
            if p and what.startswith('texture/') and what[8:] in looks.template(p):
                return self._send(200, looks.template(p)[what[8:]].read_bytes(), 'image/png')
            if p and what in ('sound-engine', 'sound-exhaust') and (p.dir / 'work/sounds' / f'{what[6:]}.wav').is_file():
                return self._send(200, (p.dir / 'work/sounds' / f'{what[6:]}.wav').read_bytes(), 'audio/wav')
            if not p or what not in FILES:
                return self._send(404, {'error': 'not found'})
            f = p.dir / FILES[what] if FILES[what] else None
            if f is None:
                name = ((p.converted() or {}).get('files') or {}).get('day' if what == 'body' else 'rim')
                f = p.dir / 'work' / Path(name).name if name else None
            if not f or not f.is_file():
                return self._send(404, {'error': 'not made yet'})
            self._send(200, f.read_bytes(), TYPES[f.suffix])

        def do_POST(self):
            name = urlparse(self.path).path.removeprefix('/api/')
            size = int(self.headers.get('Content-Length') or 0)
            if size > 8_000_000:
                self.close_connection = True
                return self._send(413, {'error': 'too large'})
            body = self.rfile.read(size)
            if not self._ours() or not self._key(self.headers.get('X-Key')) or name not in CALLS:
                return self._send(403, {'error': 'not allowed'})
            try:
                q = json.loads(body or b'{}')
                if name in ('progress', 'stop', 'browse'):      # these must answer while another call works
                    return self._send(200, getattr(app, name)(q))
                with app.lock:
                    self._send(200, getattr(app, name)(q))
            except pj.ProjectError as e:
                self._send(400, {'error': str(e)})
            except OSError as e:
                self._send(400, {'error': f'{e.strerror or e}: {e.filename or ""}'})
            except (KeyError, TypeError, ValueError, AttributeError) as e:
                self._send(400, {'error': f'That could not be used ({type(e).__name__}: {e}).'})
    return Handler


def open_window(url):
    """A window without browser bars where Edge or Chrome is there, else a tab in the usual browser."""
    import shutil
    names = ['chromium', 'google-chrome', 'google-chrome-stable', 'microsoft-edge', 'brave']
    found = next((shutil.which(n) for n in names if shutil.which(n)), None)
    if os.name == 'nt':
        for root in (os.environ.get('ProgramFiles(x86)', ''), os.environ.get('ProgramFiles', '')):
            for exe in (r'Microsoft\Edge\Application\msedge.exe', r'Google\Chrome\Application\chrome.exe'):
                if root and not found and Path(root, exe).is_file():
                    found = str(Path(root, exe))
    if found:
        try:
            subprocess.Popen([found, f'--app={url}', '--window-size=1400,900'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=settings.own_libraries_only(dict(os.environ)))
            return
        except OSError:
            pass
    webbrowser.open(url)


def open_on_phone(url, seen, wait=5):
    """Termux has two ways to open an address, and Android may block either without a word: go by whether the page was asked for."""
    import shutil
    for name in ('termux-open-url', 'termux-open'):
        opener = shutil.which(name)
        if opener:
            try:
                subprocess.run([opener, url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            except (OSError, subprocess.TimeoutExpired):
                continue
            if seen.wait(wait):
                return
    print('\nThe browser did not open by itself. Hold your finger on the address above, choose More, then Select URL,\nor copy the whole address into your browser.', flush=True)


def serve(port=0, window=True):
    app = App()
    app.server = ThreadingHTTPServer(('127.0.0.1', port), handler(app))
    app.server.daemon_threads = True
    url = f'http://127.0.0.1:{app.server.server_port}/#{app.key}'
    print('Car Mod Maker is running at', url, '\nClose it from its own Quit button, or with Ctrl+C here.', flush=True)
    if window and settings.android():
        threading.Thread(target=open_on_phone, args=(url, app.seen), daemon=True).start()
    elif window:
        open_window(url)
    try:
        app.server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if app.job:
            app.job.stop()
