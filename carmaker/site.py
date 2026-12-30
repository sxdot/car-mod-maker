"""Uploading finished mods to gtmods.site. The password is sent to the site once and never kept: only the site's session
is, in the app's settings folder. Nothing is sent unless the person presses Upload."""
import http.cookiejar
import io
import json
import os
import re
import ssl
import urllib.error
import urllib.request
from pathlib import Path

from . import settings

SITE = os.environ.get('CARMAKER_SITE', 'https://gtmods.site').rstrip('/')      # another address only for tests
COOKIE = '__Host-gtmods_session'
MAX_PICTURE, MAX_PICTURES = 4 << 20, 5


class SiteError(Exception):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):     # the session must never follow a redirect to another address
        return None


def _certificates():
    c = ssl.create_default_context()
    for f in ('/etc/ssl/certs/ca-certificates.crt', '/etc/pki/tls/certs/ca-bundle.crt'):    # the packaged Linux app looks elsewhere
        if Path(f).is_file():
            c.load_verify_locations(f)
            break
    return c


def _request(method, path, body=None, headers=None, session=None, timeout=60):
    h = {'Accept': 'application/json', 'User-Agent': 'car-mod-maker', **(headers or {})}
    if session:
        h['Cookie'] = f'{COOKIE}={session}'
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(_NoRedirect, urllib.request.HTTPSHandler(context=_certificates()), urllib.request.HTTPCookieProcessor(jar))
    try:
        with opener.open(urllib.request.Request(SITE + path, data=body, headers=h, method=method), timeout=timeout) as r:
            data, status, heads = r.read(), r.status, r.headers
    except urllib.error.HTTPError as e:
        data, status, heads = e.read(), e.code, e.headers
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise SiteError(f'{SITE} could not be reached: {getattr(e, "reason", e)}') from e
    try:
        out = json.loads(data or b'null')
    except ValueError:
        out = None
    got = re.search(rf'{COOKIE}=([^;\s]+)', ' '.join(heads.get_all('Set-Cookie') or []))
    return status, out, got[1] if got else None


def _why(status, out):
    return out['error'] if isinstance(out, dict) and out.get('error') else f'the site answered {status}'


def _file():
    return settings.folder() / 'site-session.json'


def session():
    try:
        return json.loads(_file().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def login(name, password):
    status, out, cookie = _request('POST', '/api/v1/auth/login', json.dumps({'identifier': name, 'password': password}).encode(), {'Content-Type': 'application/json'})
    if status != 200 or not cookie:
        raise SiteError(f'Signing in did not work: {_why(status, out)}.')
    user = _who(cookie)
    if not user:
        raise SiteError('Signing in did not work: the site did not say who is signed in.')
    f = _file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.unlink(missing_ok=True)
    with os.fdopen(os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w', encoding='utf-8') as h:
        json.dump({'cookie': cookie, 'user': user}, h)
    return user


def _who(cookie):
    status, me, _ = _request('GET', '/api/v1/auth/me', session=cookie)
    me = me.get('user', me) if isinstance(me, dict) else None
    return me.get('username') if status == 200 and isinstance(me, dict) else None


def logout():
    s = session()
    _file().unlink(missing_ok=True)
    if s:
        try:
            _request('POST', '/api/v1/auth/logout', b'', session=s['cookie'], timeout=10)
        except SiteError:
            pass


def user():
    """Who is signed in, asked of the site, or None."""
    s = session()
    return _who(s['cookie']) if s else None


def picture(path):
    data = Path(path).read_bytes()
    if len(data) <= MAX_PICTURE and (data[:3] == b'\xff\xd8\xff' or data[:8] == b'\x89PNG\r\n\x1a\n'):
        return data
    from PIL import Image
    out = io.BytesIO()
    Image.open(path).convert('RGB').save(out, 'JPEG', quality=90)
    if out.tell() > MAX_PICTURE:
        raise SiteError(f'{Path(path).name} is too large a picture for the site.')
    return out.getvalue()


def check(m):
    """What the site would refuse, told before anything is sent."""
    if not 2 <= len(m['name'].encode()) <= 120:
        raise SiteError('The name must have 2 to 120 letters.')
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{1,79}', m['slug']):
        raise SiteError('The page address takes small letters, digits and dashes only, 2 to 80 of them.')
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._-]{0,39}', m['version']):
        raise SiteError('The version must look like 1.0.')
    if len(m['licence'].encode()) > 160 or not m['licence'].isprintable():
        raise SiteError('The licence line is too long: at most 160 letters.')
    if not m['licence']:
        raise SiteError("Fill in the licence: people need to know what they may do with the mod.")
    if len(m['description'].encode()) > 8000 or len(m['changes'].encode()) > 4000:
        raise SiteError('The text is too long.')


def _own_mod(cookie, game, slug, name):
    path = '/api/v1/me/submissions'
    for _ in range(200):
        status, out, _c = _request('GET', path, session=cookie)
        rows = out if isinstance(out, list) else next((v for v in (out or {}).values() if isinstance(v, list)), [])
        for r in rows:
            if r.get('game') == game and (r.get('slug') == slug if r.get('slug') else r.get('name') == name):
                return r['mod_id']
        more = out.get('next') if isinstance(out, dict) else None
        if not more or not rows:
            return None
        path = f'/api/v1/me/submissions?before={more}'
    return None


class _Body:
    """The upload's bytes one after the other, telling how far it is and stopping when asked."""
    def __init__(self, data, told, stopped):
        self.data, self.at, self.told, self.stopped = memoryview(data), 0, told, stopped

    def read(self, n=-1):
        if self.stopped():
            raise SiteError('Stopped.')
        n = 65536 if n is None or n < 0 else n
        part = self.data[self.at:self.at + n]; self.at += len(part)
        self.told(self.at / max(1, len(self.data)))
        return bytes(part)


def upload(game, archive, pictures, m, told=lambda share: None, stopped=lambda: False):
    """Send one mod. m: name, slug, version, description, changes, licence. Gives {address, state, new}."""
    check(m)
    s = session()
    if not s:
        raise SiteError('Sign in to gtmods.site first.')
    status, there, _ = _request('GET', f'/api/v1/mods/{game}/{m["slug"]}', session=s['cookie'])
    if status not in (200, 404):
        raise SiteError(f'The site could not be asked about this mod: {_why(status, there)}.')
    mod = _own_mod(s['cookie'], game, m['slug'], (there or {}).get('name') if status == 200 else m['name'])
    if status == 200 and not mod:
        raise SiteError(f'Somebody else already has a mod at {game}/{m["slug"]}. Choose another page address.')
    meta = {'Version': m['version'], 'Changelog': m['changes'], 'License': m['licence'], 'PackageFormat': 'native'}
    if not mod:
        meta.update(Name=m['name'], Slug=m['slug'], Game=game, Category='cars', Description=m['description'])
    head = json.dumps(meta).encode()
    images = [picture(p) for p in pictures[:MAX_PICTURES]]
    data = head + b''.join(images) + Path(archive).read_bytes()
    headers = {'Content-Type': 'application/vnd.gtmods.upload', 'X-GTMods-Upload': '1', 'X-GTMods-Metadata-Length': str(len(head)), 'Content-Length': str(len(data))}
    if images:
        headers['X-GTMods-Screenshot-Length'] = ','.join(str(len(i)) for i in images)
    if stopped():
        raise SiteError('Stopped.')
    status, out, _ = _request('POST', f'/api/v1/mods/{mod}/versions' if mod else '/api/v1/mods/upload', _Body(data, told, stopped), headers, s['cookie'], timeout=600)
    if status == 401:
        raise SiteError('You are no longer signed in to gtmods.site. Sign in again.')
    if status != 201:
        raise SiteError(f'The site did not take it: {_why(status, out)}.')
    return dict(address=f'{SITE}/mods/{game}/{m["slug"]}', state=(out or {}).get('status'), new=not mod)
