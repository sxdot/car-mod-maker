"""A car's own sounds. soundpack.py (from the R-Spec Sound Maker) makes the banks; this runs it for a project.

GT4 R-Spec reads them from the car's [sounds]. The other games know a sound by its number: the same banks go into
files/sound/ under a number no disc uses. GT3 plays its banks at 44.1 kHz and at half the volume scale."""
import array
import hashlib
import json
import re
import shutil
import struct
import sys
import wave
import zipfile
import zlib
from pathlib import Path

LOOPS = {'engine': 'Engine', 'exhaust': 'Exhaust'}
VOLUME = dict(engine=20000, exhaust=24000)      # soundpack.py's own
EFFECTS = ('turbo', 'blow_off', 'gear_whine', 'backfire')
AUDIO = ('.wav', '.flac', '.ogg', '.mp3', '.aif', '.aiff')


def number(label):
    return 62000 + zlib.crc32(label.encode()) % 3400


def revs(name):
    """The revs in a file's name, or None."""
    found = [int(x) for x in re.findall(r'\d+', Path(name).stem) if 200 <= int(x) <= 32000]
    return found[-1] if found else None


def read_wav(path, rate=None):
    """A plain WAV file without ffmpeg -> (mono samples -1..1, rate); None when it needs ffmpeg."""
    try:
        with wave.open(str(path), 'rb') as w:
            n, width, hz, data = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.readframes(w.getnframes())
    except (wave.Error, EOFError):
        return None
    if width not in (1, 2, 3, 4) or hz > 48000 or (rate and rate != hz):
        return None
    if width == 1:
        v = [(b - 128) / 128 for b in data]
    elif width == 3:
        v = [int.from_bytes(data[i:i + 3], 'little', signed=True) / 8388608 for i in range(0, len(data) - 2, 3)]
    else:
        a = array.array('h' if width == 2 else 'i', data[:len(data) // width * width])
        if sys.byteorder == 'big':
            a.byteswap()
        v = [x / (1 << (8 * width - 1)) for x in a]
    return [sum(v[i:i + n]) / n for i in range(0, len(v) - n + 1, n)], hz


def for_gt3(bank):
    d = bytearray(bank)
    count, table = struct.unpack_from('<II', d, 0x18)
    for i in range(count):
        at = table + 16 * i + 6
        volume, pitch = struct.unpack_from('<hI', d, at)
        struct.pack_into('<hI', d, at, min(16383, volume // 2), round(pitch * 48000 / 44100))
    return bytes(d)


def main(spec):
    """In a process of its own, as it takes a while: {"out": folder, "fade": ms, "loops": {kind: {revs: file}}}."""
    from . import soundpack as sp
    ffmpeg = sp.read_audio

    def read(path, rate=None):
        got = read_wav(path, rate)
        if got is None:
            if not shutil.which(sp.FFMPEG):
                sp.die(f'{Path(path).name} is not a plain WAV file of up to 48 kHz. Save it as 16-bit WAV, or install ffmpeg.')
            return ffmpeg(path, rate)
        if len(got[0]) < 56:
            sp.die(f'{Path(path).name} is too short.')
        return got
    sp.read_audio = read
    job = json.loads(Path(spec).read_text(encoding='utf-8')); out = Path(job['out'])
    for kind, files in job['loops'].items():
        print(f'{LOOPS[kind]}:', flush=True)
        bank = sp.build_bank({int(r): Path(f) for r, f in files.items()}, VOLUME[kind], job['fade'])
        (out / f'{kind}.engn').write_bytes(bank)
        _, layers = sp.parse_bank(out / f'{kind}.engn')
        for x in layers:
            s, loop = sp.decode(bank, x['at']); x['pcm'] = s[loop or 0:]
        mix, _, _ = sp.sweep(layers, 8)
        sp.write_wav(out / f'{kind}.wav', mix, sp.UNITY)


def key(sounds, folder):
    h = hashlib.sha256(json.dumps(sounds, sort_keys=True).encode())
    for rows in (sounds.get('engine', []), sounds.get('exhaust', [])):
        for r in rows:
            h.update((folder / r['file']).read_bytes())
    return h.hexdigest()


def pack(p):
    """Put the finished sounds into both packed mods and their ZIPs."""
    s, made, label, mod = p.app['sounds'], p.dir / 'work/sounds', p.doc['project']['label'], p.doc['project']['mod']
    n = f'{number(label):05d}'
    own = f'sounds/{label}_'         # body kits share one mod folder: every car's files need names of their own
    add = {'gt3r': {}, 'gt4r': {}}
    for kind, folders in (('engine', ['engine']), ('exhaust', [f'{a}{i}' for a in ('normal', 'turbo') for i in range(4)])):
        if s.get(kind):
            bank = (made / f'{kind}.engn').read_bytes()
            add['gt4r'][f'{own}{kind}.engn'] = bank
            for f in folders:
                add['gt3r'][f'files/sound/{f}/{n}'] = for_gt3(bank); add['gt4r'][f'files/sound/{f}/{n}'] = bank
    for e in EFFECTS:
        if s.get(e):
            add['gt4r'][f'{own}{e}{Path(s[e]).suffix.lower()}'] = (p.dir / s[e]).read_bytes()
    for z in p.zips():
        game = z.stem[-4:].lower()
        with zipfile.ZipFile(z, 'a', zipfile.ZIP_DEFLATED) as f:
            for name, data in add.get(game, {}).items():
                to = p.dir / game / mod / name
                to.parent.mkdir(parents=True, exist_ok=True); to.write_bytes(data)
                f.write(to, f'{mod}/{name}')


def sections(d, s, label):
    """What the car's files say about the sounds."""
    if s.get('engine') or s.get('exhaust'):
        d.setdefault('powertrain', {})['sound_id'] = number(label)
    own = {k: f'sounds/{label}_{k}.engn' for k in LOOPS if s.get(k)}
    own.update({e: f'sounds/{label}_{e}{Path(s[e]).suffix.lower()}' for e in EFFECTS if s.get(e)})
    if own:
        d.setdefault('gt4r', {})['sounds'] = {**d.get('gt4r', {}).get('sounds', {}), **own}
