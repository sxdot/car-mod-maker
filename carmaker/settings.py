"""The user's own settings: where Blender, the game tools and the discs are. Kept outside every project."""
import json
import os
import shutil
import sys
from pathlib import Path

DEFAULTS = {'blender': '', 'gt3tool': '', 'gt4tool': '', 'gt3r': '', 'gt4r': '', 'iso3': '', 'iso4': '', 'author': '', 'projects': '', 'recent': []}


def android():
    """Whether this runs in Termux on a phone."""
    return 'com.termux' in os.environ.get('PREFIX', '')


def phone_folder():
    """The phone's own files, when Termux may see them."""
    d = Path.home() / 'storage/shared'
    return d.resolve() if android() and d.is_dir() else None


def share(files):
    """On a phone other apps cannot see Termux's folders: put finished mods into Download too. Gives where, or None."""
    d = phone_folder()
    if not d:
        return None
    to = d / 'Download' / 'CarModMaker'
    to.mkdir(parents=True, exist_ok=True)
    for f in files:
        shutil.copyfile(f, to / f.name)
    return 'Download/CarModMaker'


def folder():
    if os.environ.get('CARMAKER_CONFIG'):
        return Path(os.environ['CARMAKER_CONFIG'])
    if os.name == 'nt':
        return Path(os.environ.get('APPDATA', Path.home())) / 'CarModMaker'
    return Path(os.environ.get('XDG_CONFIG_HOME', Path.home() / '.config')) / 'car-mod-maker'


def load():
    s = dict(DEFAULTS)
    try:
        s.update({k: v for k, v in json.loads((folder() / 'settings.json').read_text(encoding='utf-8')).items() if k in DEFAULTS})
    except (OSError, ValueError):
        pass
    if not s['projects']:
        s['projects'] = str(Path.home() / 'CarMods')
    for tool in ('gt3tool', 'gt4tool'):
        s[tool] = s[tool] or shutil.which(tool) or ''
    for game, tool in (('gt3r', 'gt3tool'), ('gt4r', 'gt4tool')):       # the games lie beside their tools
        beside = Path(s[tool]).with_name(game + ('.exe' if os.name == 'nt' else '')) if s[tool] else None
        s[game] = s[game] or (str(beside) if beside and beside.is_file() else '') or shutil.which(game) or ''
    s['blender'] = s['blender'] or find_blender()
    return s


def save(new):
    s = load()
    s.update({k: v for k, v in new.items() if k in DEFAULTS})
    folder().mkdir(parents=True, exist_ok=True)
    tmp = folder() / 'settings.json.new'
    tmp.write_text(json.dumps(s, indent=1), encoding='utf-8')
    tmp.replace(folder() / 'settings.json')
    return s


def find_blender():
    found = shutil.which('blender')
    if found:
        return found
    if os.name == 'nt':
        roots = {os.environ.get('ProgramFiles', r'C:\Program Files'), os.environ.get('ProgramW6432', r'C:\Program Files')}
        hits = [f for r in roots for f in Path(r, 'Blender Foundation').glob('Blender*/blender.exe')]
        hits += Path(os.environ.get('ProgramFiles(x86)', r'C:\Program Files (x86)'), 'Steam/steamapps/common/Blender').glob('blender.exe')
        if hits:
            return str(max(hits, key=lambda f: f.stat().st_mtime))
    mac = Path('/Applications/Blender.app/Contents/MacOS/Blender')
    return str(mac) if sys.platform == 'darwin' and mac.exists() else ''


def problems(s):
    """What is missing, in words: {setting: message}. Only Blender stops the work; the rest switches features off."""
    out = {}
    if not s['blender'] or not Path(s['blender']).is_file():
        out['blender'] = 'Blender was not found. Install Blender 4.2 or newer from blender.org, then choose its program file.'
    for key, what in (('gt3tool', 'gt3tool, which comes with GT3 Revisited'), ('gt4tool', 'gt4tool, which comes with GT4 Revisited'),
                      ('iso3', 'your Gran Turismo 3 disc image'), ('iso4', 'your Gran Turismo 4 disc image')):
        if not s[key] or not Path(s[key]).is_file():
            out[key] = f'Choose {what}.'
    for key, what in (('gt3r', 'GT3 Revisited'), ('gt4r', 'GT4 Revisited')):
        if not s[key] or not Path(s[key]).is_file():
            out[key] = f"Choose {what}'s own program. Only the in-game screenshots need it."
    return out


def own_libraries_only(env):
    """The packaged Linux app points programs at its own libraries; Blender and the game tools must find theirs again."""
    if getattr(sys, 'frozen', False) and sys.platform.startswith('linux'):
        old = env.pop('LD_LIBRARY_PATH_ORIG', None)
        env.pop('LD_LIBRARY_PATH', None)
        if old:
            env['LD_LIBRARY_PATH'] = old
    return env


def environment(s):
    """carkit reads the tools from the environment, so no personal path ends up in a project's car.toml."""
    env = own_libraries_only(dict(os.environ))
    for key, name in (('blender', 'BLENDER'), ('gt3tool', 'GT3TOOL'), ('gt4tool', 'GT4TOOL'), ('iso3', 'GT3_ISO'), ('iso4', 'GT4_ISO')):
        env[name] = s[key] or str(folder() / f'no-{key}')   # a path that does not exist: carkit then says what is missing
    env['PYTHONUTF8'] = '1'
    return env
