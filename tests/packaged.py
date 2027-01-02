"""Tries a packaged app: python tests/packaged.py <its program>. No Blender, games or discs needed."""
import json
import math
import os
import struct
import subprocess
import sys
import tempfile
import urllib.request
import wave
from pathlib import Path

exe = str(Path(sys.argv[1]).resolve())
if os.name == 'nt' and not exe.endswith('.exe'):
    exe += '.exe'
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    tmp = Path(tmp)
    env = {**os.environ, 'CARMAKER_CONFIG': str(tmp / 'settings')}
    out = subprocess.run([exe, '--carkit', '--help'], capture_output=True, text=True, timeout=60, env=env)
    assert out.returncode == 0 and 'prepare' in out.stdout, out
    loops = {}
    for rpm in (1000, 3000):
        f = tmp / f'loop_{rpm:05d}.wav'; loops[str(rpm)] = str(f)
        with wave.open(str(f), 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
            w.writeframes(b''.join(struct.pack('<h', int(9000 * math.sin(i * rpm / 9000))) for i in range(2800)))
    job = tmp / 'job.json'
    job.write_text(json.dumps(dict(out=str(tmp), fade=20, loops={'engine': loops})))
    out = subprocess.run([exe, '--sounds', str(job)], capture_output=True, text=True, timeout=120, env=env)
    assert (tmp / 'engine.engn').is_file() and (tmp / 'engine.wav').is_file(), out
    app = subprocess.Popen([exe, '--no-window'], stdout=subprocess.PIPE, text=True, env=env)
    try:
        address = next(x for x in app.stdout.readline().split() if x.startswith('http'))
        base, key = address.split('/#')

        def call(name, body=None):
            q = urllib.request.Request(f'{base}/api/{name}', json.dumps(body or {}).encode(), {'X-Key': key})
            return json.load(urllib.request.urlopen(q, timeout=30))
        assert b'Car Mod Maker' in urllib.request.urlopen(base + '/', timeout=30).read()
        for f in ('app.js', 'viewer.js', 'three.min.js', 'style.css', 'livery.html', 'livery.js', 'livery.css'):
            assert len(urllib.request.urlopen(f'{base}/{f}', timeout=30).read()) > 500
        print('version', call('state')['version'])
        assert call('account') == {'user': None}
        call('quit')
        assert app.wait(30) == 0
    finally:
        if app.poll() is None:
            app.kill()
print('the packaged app works')
