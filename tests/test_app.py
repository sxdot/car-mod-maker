"""Quick tests: no Blender, no game discs. Run: python3 -m unittest discover -s tests"""
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import unittest
import urllib.error
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / 'carkit')]
from carmaker import donors, finished, glbtex, inifile, lamplines, tuning, guess, jobs, project as pj, server, tomlw


def part(name, lo, hi, *mats):
    return dict(name=name, lo=lo, hi=hi, faces=10, mats=list(mats))


def car(tyre='tyre', rim='rim', extra=()):
    """A plain 4 m car, nose at -y."""
    out = [part('shell', [-0.9, -2, 0.2], [0.9, 2, 1.4], 'carpaint'), part('front lights', [-0.8, -2, 0.6], [0.8, -1.8, 0.8], 'headlight'),
           part('rear lights', [-0.8, 1.8, 0.6], [0.8, 2, 0.8], 'taillight')]
    for i, (x, y) in enumerate([(0.75, -1.3), (-0.75, -1.3), (0.75, 1.3), (-0.75, 1.3)]):
        out.append(part(f'{tyre}{i}', [x - 0.1, y - 0.3, 0], [x + 0.1, y + 0.3, 0.6], 'black'))
        out.append(part(f'{rim}{i}', [x - 0.09, y - 0.21, 0.09], [x + 0.09, y + 0.21, 0.51], 'alu'))
        out.append(part(f'thing{i}', [x - 0.02, y - 0.13, 0.17], [x + 0.0, y + 0.13, 0.43], 'steel'))
    return out + list(extra)


def inspection(objects):
    names = {m for o in objects for m in o['mats']}
    return dict(objects=objects, materials={m: dict(base=[1, 1, 1, 1], alpha=1.0, blend=None, textures=[]) for m in names},
                asset=dict(extras=dict(author='Ann (https://example.com/ann)', license='CC-BY-4.0 (http://x)', source='https://example.com/m')))


class Temp(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp = Path(t.name)
        os.environ['CARMAKER_CONFIG'] = str(self.tmp / 'cfg')

    def make(self, objects=None):
        (self.tmp / 'm.glb').write_bytes(b'glTF')
        p = pj.Project.create(self.tmp / 'cars/x', self.tmp / 'm.glb', 'Šmoda Ünit; 1992', 'Me')
        (p.dir / 'work/inspection.json').write_text(json.dumps(inspection(objects or car())))
        p.after_import()
        return p


class Toml(unittest.TestCase):
    def test_round_trip(self):
        doc = {'a': 1, 'x': {'s': 'q"\\\n\x7fé', 'b': True, 'f': 0.5, 'l': [[1, 2.5], [3, 4]], 'sub': {'k': 'v'}, 'rows': [{'n': 1, 'deep': {'z': 2}}, {'n': 2}]},
               'paints': {'Red = "hot"': '#ff0000'}, 'm': [{'match': r'^a\.b$'}, {}], 'empty': {}}
        self.assertEqual(tomllib.loads(tomlw.dumps(doc)), doc)


class Guesses(unittest.TestCase):
    def test_named_and_unnamed_wheels(self):
        for names in (('tyre', 'rim'), ('Object_', 'Mesh_')):
            r = guess.part_roles(car(*names))
            self.assertEqual({r[f'{names[0]}{i}'] for i in range(4)}, {'tyre'}, names)
            self.assertEqual({r[f'{names[1]}{i}'] for i in range(4)}, {'rim'}, names)
            self.assertEqual({r[f'thing{i}'] for i in range(4)}, {'wheel'}, names)
            self.assertEqual(r['shell'], 'body')

    def test_lookalikes_stay_on_the_body(self):
        r = guess.part_roles(car(extra=[part('trim', [-0.9, -1, 0.2], [0.9, 1, 0.5], 'x'), part('steering_wheel', [0.2, -0.4, 0.3], [0.6, -0.3, 0.7], 'x'),
                                        part('door rubber', [0.7, -0.5, 0.5], [0.9, 0.5, 1.0], 'int_rubber'), part('ground_shadow', [-3, -5, 0], [3, 5, 0], 'x')]))
        self.assertEqual([r[n] for n in ('trim', 'steering_wheel', 'door rubber', 'ground_shadow')], ['body', 'body', 'body', 'delete'])

    def test_front(self):
        objects = car()
        roles = {'headlight': 'head', 'taillight': 'tail'}
        self.assertEqual(guess.front(objects, roles), ('-y', True))
        turned = [dict(o, lo=[-o['hi'][1], o['lo'][0], o['lo'][2]], hi=[-o['lo'][1], o['hi'][0], o['hi'][2]]) for o in objects]
        self.assertEqual(guess.front(turned, roles), ('+x', True))
        self.assertFalse(guess.front([o for o in objects if 'lights' not in o['name']], {})[1])

    def test_materials(self):
        for name, role in {'carPaint': 'paint', 'WindowGlass': 'glass', 'Tail_Light': 'tail', 'headlight_glass': 'glass', 'headlight': 'head', 'DRL': 'drl',
                           'chrome_trim': 'chrome', 'interior_metal': 'plain', 'decals': 'livery', 'discovery': 'plain', 'break_light': 'tail',
                           'Car_Plastic_Detail': 'plain', 'PlasticDetail': 'plain', 'black': 'plain', 'Autolack': 'paint', 'taillight': 'tail', 'RearTail': 'tail',
                           'gauge_emissive': 'plain', 'gauge_glass': 'glass', 'Car_Plastic_Detail_Ext_Door': 'plain', 'paint_details': 'paint'}.items():
            self.assertEqual(guess.material_role(name), role, name)

    def test_shared_beginning_is_ignored(self):
        names = ['Vehicle_Exterior_mm_' + x for x in ('ext', 'misc', 'windows', 'lights')]
        self.assertEqual(list(guess.material_roles({n: {} for n in names}).values()), ['paint', 'plain', 'glass', 'head'])

    def test_plain_lights_do_not_tell_the_front(self):
        objects = [o for o in car() if o['name'] != 'front lights']
        self.assertFalse(guess.front([dict(o, name='x', mats=['lights']) if o['name'] == 'rear lights' else o for o in objects], {'lights': 'head'})[1])

    def test_role_names_mean_their_role_to_carkit(self):
        """The new material names must hold their own role's words and nobody else's, in the order the games read them."""
        order = [('paint', ('paint', 'body')), ('glass', ('glass', 'window')), ('chrome', ('chrome', 'metal')), ('tail', ('brake', 'tail')), ('lamp', ('head', 'lamp', 'light'))]
        for role, stem in guess.ROLES.items():
            got = next((r for r, words in order for w in words if w in stem), 'plain')
            self.assertEqual(got, {'livery': 'plain', 'head': 'lamp', 'drl': 'lamp'}.get(role, role))


class Projects(Temp):
    def test_new_project_makes_a_file_carkit_reads(self):
        p = self.make()
        p.change({'set': {'maker.name': 'Ferrari', 'maker.country_name': 'Italy', 'source.wheelbase_m': 2.6, 'gt3r.car.donor': 'a', 'gt4r.car.donor': 'b'}, 'kind': 'race'})
        d = tomllib.loads((p.dir / 'car.toml').read_text(encoding='utf-8'))
        self.assertRegex(d['project']['label'], r'^[a-z0-9_]{1,24}$')
        self.assertNotIn(';', d['project']['title'])
        self.assertEqual((d['source']['front'], d['maker']['region'], d['maker']['country'], d['maker']['gt3r'], d['maker']['gt4r']), ('-y', 'it', 'IT', True, True))
        self.assertEqual((d['gt3r']['car']['category'], d['gt4r']['car']['category'], d['car']['maker']), ('race', 'racing', 'Ferrari'))
        self.assertIn('Ann (https://example.com/m), licensed CC-BY-4.0', d['credits']['readme'])
        for key, names in (('tyres', ['tyre0']), ('rim', ['rim3']), ('wheels', ['thing1', 'rim0', 'tyre2'])):
            for n in names:
                self.assertRegex(n, d['source']['parts'][key])
            self.assertNotRegex('shell', d['source']['parts'][key])
        first = lambda key: next(r for r in d['materials'] if re.search(r['match'], key, re.I))
        self.assertEqual([first(k)['name'] for k in ('shell/carpaint', 'rim/alu', 'front lights/headlight')], ['paint_body', 'metal_shiny', 'head_lamp'])
        self.assertFalse(any(must for k in p.todo().values() for must, _ in k))

    def test_nothing_in_the_form_can_break_the_project(self):
        p = self.make()
        for path in ('project.title', 'project.mod', 'project.label', 'source.file', 'raw.x', 'car'):
            with self.assertRaises(pj.ProjectError):
                p.change({'set': {path: ''}})
        p.change({'set': {'car.name': '', 'credits.version': '', 'wheel.brand': ''}})
        self.assertEqual(p.car_toml()['car']['name'], p.doc['project']['title'])
        pj.Project(p.dir)

    def test_exhausts_go_to_gt4_only(self):
        p = self.make()
        p.change({'exhausts': [dict(at=[0.4, 0.3, -2.1], dir=[0, 0, -2])]})
        self.assertEqual(p.car_toml()['gt4r']['model'], {'exhaust': '0.400 0.300 -2.100 0.000 0.000 -1.000'})
        self.assertNotIn('model', p.car_toml().get('gt3r', {}))
        p.change({'exhausts': []})
        self.assertNotIn('model', p.car_toml()['gt4r'])

    def test_smoke(self):
        p = self.make()
        p.change({'smoke': dict(color='#112233', amount=9, idle=0.1, size=1, rpm='3000:80, 1500:25')})
        self.assertEqual(p.car_toml()['gt4r']['exhaust_smoke'], dict(color='#112233', amount=4, idle=0.1, size=1, rpm='1500:25 3000:80'))
        self.assertTrue(p.todo()['extras'])
        for bad in (dict(color='x'), dict(rpm='fast'), dict(rpm='1000:200'), dict(amount='a')):
            with self.assertRaises(pj.ProjectError):
                p.change({'smoke': bad})
        p.change({'smoke': None})
        self.assertNotIn('exhaust_smoke', p.car_toml().get('gt4r', {}))

    def test_own_sounds(self):
        import math, wave, zipfile
        from carmaker import soundpack, sounds
        p = self.make()
        src = p.dir.parent / 'loops'; src.mkdir()
        for rpm in (1000, 3000):
            with wave.open(str(src / f'eng_{rpm:05d}.wav'), 'wb') as w:
                w.setnchannels(2); w.setsampwidth(2); w.setframerate(22050)
                w.writeframes(b''.join(struct.pack('<hh', *[int(9000 * math.sin(i * rpm / 9000))] * 2) for i in range(2800)))
        p.change_sounds(dict(kind='engine', add=[str(f) for f in sorted(src.iterdir())]))
        p.change_sounds(dict(kind='backfire', file=str(src / 'eng_01000.wav')))
        self.assertEqual([r['rpm'] for r in p.app['sounds']['engine']], [1000, 3000])
        d, label = p.car_toml(), p.doc['project']['label']
        self.assertEqual(d['gt4r']['sounds'], {'engine': f'sounds/{label}_engine.engn', 'backfire': f'sounds/{label}_backfire.wav'})
        n = d['powertrain']['sound_id']
        self.assertTrue(62000 <= n <= 65535)
        j = jobs.Job('sounds', p); j._work()
        self.assertEqual((j.state, j.error), ('done', ''), j.lines)
        self.assertEqual(p.sounds_made(), ['engine'])
        (p.dir / 'dist').mkdir(exist_ok=True)
        for g in ('GT3R', 'GT4R'):
            with zipfile.ZipFile(p.dir / f'dist/x_{g}.zip', 'w') as z:
                z.writestr('a', 'a')
        j.packed()
        mod = p.doc['project']['mod']
        three, four = (zipfile.ZipFile(p.dir / f'dist/x_{g}.zip') for g in ('GT3R', 'GT4R'))
        self.assertEqual(set(three.namelist()), {'a', f'{mod}/files/sound/engine/{n}'})
        self.assertEqual(set(four.namelist()), {'a', f'{mod}/files/sound/engine/{n}', f'{mod}/sounds/{label}_engine.engn', f'{mod}/sounds/{label}_backfire.wav'})
        (src / 'gt3.engn').write_bytes(three.read(f'{mod}/files/sound/engine/{n}'))
        _, layers = soundpack.parse_bank(src / 'gt3.engn')
        self.assertEqual([(x['rpm'], x['volume'], round(x['rate'] / 24000, 1)) for x in layers], [(1000, 10000, 1.0), (3000, 10000, 1.0)])
        three.close(); four.close()
        p.change_sounds(dict(kind='engine', rows=[dict(file=p.app['sounds']['engine'][0]['file'], rpm=None)]))
        self.assertTrue(p.sound_problem())

    def test_curve_calculator(self):
        from carmaker import curves
        doc = {'engine': dict(power_ps=139, power_rpm=6100, torque_nm=168, torque_rpm=4600, redline_rpm=7000)}
        c = curves.look(doc, {})
        self.assertEqual((c['power'][0], c['torque']), (139, [168, 4600]))
        self.assertEqual(curves.look(doc, {'text': c['text'], 'scale_nm': 200})['torque'][0], 200)
        self.assertAlmostEqual(curves.look(doc, {'text': '3000:100 6000:139', 'unit': 'ps'})['points'][1][2], 139, delta=1)
        # a wide gap between the peak and the highest rpm must not leave the engine without any pull
        wide = dict(power_ps=228, power_rpm=4200, torque_nm=407, torque_rpm=3200, redline_rpm=6000)
        c = curves.look({'engine': wide}, {})
        self.assertGreater(min(x[2] for x in c['points'] if x[0] > 4200), 150)
        self.assertEqual(c['power'][::2], [228, 4200])
        self.assertEqual(curves.written(wide), c['text'])
        for bad in ('x', '1000:5', '1000:5 1000:6'):
            with self.assertRaises(pj.ProjectError):
                curves.look(doc, {'text': bad})

    def test_reverse_gear(self):
        p = self.make()
        p.change({'set': {'drivetrain.reverse': -3.46}})     # some spec sheets write it so
        self.assertEqual(tomllib.loads((p.dir / 'car.toml').read_text())['drivetrain'], {'reverse': 3.46})
        for bad in (0.05, 0, 100, 'fast'):
            with self.assertRaises(pj.ProjectError):
                p.change({'set': {'drivetrain.reverse': bad}})
        p.change({'set': {'drivetrain.reverse': None}})
        self.assertNotIn('drivetrain', p.car_toml())

    def test_makers(self):
        p = self.make()
        for name, bring in (('Volkswagen', (False, False)), ('Citroën', (False, False)), ('Mercedes', (False, False)), ('Volvo', (True, False)), ('Koenigsegg', (True, True))):
            p.change({'set': {'maker.name': name}})
            d = p.car_toml()
            self.assertEqual((d['maker']['gt3r'], d['maker']['gt4r']), bring, name)
        self.assertNotIn('maker', p.doc.get('gt4r', {}).get('car', {}))      # Mercedes' GT4 spelling must not stick to the next maker

    def test_part_with_its_own_material_and_odd_names(self):
        p = self.make(car(extra=[part('Flap (1)|a+b', [0, 0, 1], [0.1, 0.1, 1.1], 'carpaint')]))
        p.change({'only_part': {'Flap (1)|a+b': {'role': 'glass', 'alpha': 0.5}}})
        rules = p.car_toml()['materials']
        first = lambda key: next(r for r in rules if re.search(r['match'], key, re.I))
        self.assertEqual((first('Flap (1)|a+b/carpaint')['alpha'], first('shell/carpaint')['name']), (0.5, 'paint_body'))

    def test_measures_come_from_the_body_unless_given(self):
        p = self.make()
        (p.dir / 'work/conversion.json').write_text(json.dumps(dict(length_m=4.0, width_m=1.7, height_m=1.4, track_front_m=1.42, track_rear_m=1.46)))
        p.change({'set': {'source.wheelbase_m': 2.47, 'body.width_mm': 1680}})
        b = p.car_toml()['body']
        self.assertEqual((b['wheelbase_mm'], b['length_mm'], b['width_mm'], b['front_track_mm']), (2470, 4000, 1680, 1420))
        self.assertNotIn('length_mm', p.doc['body'])

    def test_engine_needs_all_figures(self):
        p = self.make()
        p.change({'set': {'engine.power_ps': 100}})
        self.assertNotIn('engine', p.car_toml())
        p.change({'set': {'engine.power_rpm': 6000, 'engine.torque_nm': 150, 'engine.torque_rpm': 4000, 'engine.redline_rpm': 7000}})
        self.assertIn('engine', p.car_toml())
        self.assertEqual(p.car_toml()['powertrain']['max_rpm'], 7000)       # carkit's top speed fit needs the section

    def test_hand_made_project_keeps_what_the_app_does_not_know(self):
        d = self.tmp / 'old'
        (d / 'work').mkdir(parents=True)
        text = '''# note
[project]
title = "T"
mod = "t"
label = "t"
model = "t"
[source]
file = "a.glb"
front = "-y"
wheelbase_m = 2.6
[source.parts]
tyres = "^tyre"
wheels = "^(tyre|rim|thing)"
rim = "^rim0"
[[materials]]
match = "headlight"
name = "head_lamp_x"
alpha = 0.7
[[materials]]
match = ".*"
name = "paint_body"
[air_brake]
mode = "speed"
[[lamps.head]]
at = [[0.5, 0.6, 1.9]]
color = [1, 1, 1]
power = 9
[credits]
readme = "mine"
'''
        (d / 'car.toml').write_text(text)
        (d / 'work/inspection.json').write_text(json.dumps(inspection(car())))
        p = pj.Project(d); p.after_import()
        old, new = tomllib.loads(text), tomllib.loads((d / 'car.toml').read_text())
        self.assertEqual(new, old)
        self.assertEqual((d / 'car.toml.before-app').read_text(), text)
        self.assertEqual({r['name']: r['role'] for r in p.materials()}['headlight'], 'head')
        p.change({'materials': {'taillight': {'role': 'tail'}}, 'parts': {'rim1': 'rim'}})
        new = tomllib.loads((d / 'car.toml').read_text())
        self.assertEqual((new['materials'][0]['name'], new['materials'][1:]), ('tail_lamp', old['materials']))
        self.assertRegex('rim1', new['source']['parts']['rim'])
        self.assertEqual((new['air_brake'], new['credits'], new['lamps']), (old['air_brake'], old['credits'], old['lamps']))

    def test_reopening_loses_nothing_and_hand_edits_win(self):
        p = self.make()
        p.change({'set': {'maker.name': 'Mercedes', 'maker.country_name': 'Germany', 'engine.power_ps': 100}, 'lamps': [dict(kind='rear', at=[[0.6, 0.7, -1.9]])]})
        q = pj.Project(p.dir)
        self.assertEqual((q.doc, q.app), (p.doc, p.app))
        q.save()
        f = p.dir / 'car.toml'
        f.write_text(f.read_text(encoding='utf-8').replace('Germany', '').replace('name = "head_lamp"', 'name = "head_lamp_mine"') + '\n[night]\nx = 1\n', encoding='utf-8')
        want = tomllib.loads(f.read_text(encoding='utf-8'))
        r = pj.Project(p.dir); r.save()
        self.assertEqual(tomllib.loads(f.read_text(encoding='utf-8')), want)
        self.assertEqual((r.app['made_here'], r.app['parts']['tyre0'], len(r.lamp_list())), (False, 'tyre', 1))

    def test_side_files_and_zip(self):
        src = self.tmp / 'dl'; (src / 'tex').mkdir(parents=True)
        (self.tmp / 'secret.png').write_bytes(b'x'); (src / 'a.bin').write_bytes(b'b'); (src / 'tex/a b.png').write_bytes(b'p')
        (src / 's.gltf').write_text(json.dumps(dict(buffers=[dict(uri='a.bin')], images=[dict(uri='tex/a%20b.png'), dict(uri='../secret.png')])))
        refs = self.tmp / 'refs'; pj.bring_in(src / 's.gltf', refs)
        self.assertEqual({f.relative_to(refs).as_posix() for f in refs.rglob('*') if f.is_file()}, {'s.gltf', 'a.bin', 'tex/a b.png'})
        with zipfile.ZipFile(self.tmp / 'k.zip', 'w') as z:
            z.writestr('../../out.txt', 'x'); z.writestr('car/collider.kn5', 'c' * 99); z.writestr('car/car.kn5', 'd')
        self.assertEqual(pj.bring_in(self.tmp / 'k.zip', self.tmp / 'r2').name, 'car.kn5')
        self.assertFalse((self.tmp / 'out.txt').exists() or (self.tmp.parent / 'out.txt').exists())

    def test_failed_start_leaves_nothing(self):
        (self.tmp / 'x.txt').write_text('x')
        with self.assertRaises(pj.ProjectError):
            pj.Project.create(self.tmp / 'cars/y', self.tmp / 'x.txt', 'Y', '')
        self.assertFalse((self.tmp / 'cars/y').exists())


class OwnWheels(Temp):
    def glb(self, path, tri):
        """A GLB with these triangles and nothing else."""
        import numpy as np
        tri = np.asarray(tri, np.float32); n = len(tri) * 3
        data = tri.tobytes() + np.arange(n, dtype=np.uint32).tobytes()
        j = json.dumps(dict(meshes=[dict(primitives=[dict(attributes=dict(POSITION=0), indices=1)])],
                            accessors=[dict(bufferView=0, componentType=5126, count=n, type='VEC3'), dict(bufferView=1, componentType=5125, count=n, type='SCALAR')],
                            bufferViews=[dict(byteLength=n * 12), dict(byteOffset=n * 12, byteLength=n * 4)])).encode()
        j += b' ' * (-len(j) % 4)
        path.write_bytes(b'glTF' + struct.pack('<II', 2, 28 + len(j) + len(data)) + struct.pack('<I', len(j)) + b'JSON' + j + struct.pack('<I', len(data)) + b'BIN\0' + data)

    def bare(self):
        """A plain 4 m body, nose ahead (+z), with wheel arches 0.35 m round at z = 1.25 and -1.3; car frame, triangles."""
        import numpy as np
        out = []
        z = np.linspace(-2, 2, 161)
        def under(v):
            for c in (1.25, -1.3):
                if abs(v - c) < 0.35:
                    return 0.3 + (0.35 ** 2 - (v - c) ** 2) ** 0.5
            return 0.2
        for a, b in zip(z, z[1:]):
            for x in (-0.85, 0.85):
                p, q, r, s = [x, under(a), a], [x, under(b), b], [x, 1.2, b], [x, 1.2, a]
                out += [[p, q, r], [p, r, s]]
        return np.array(out)

    def test_arches_are_found_whichever_way_the_car_lies(self):
        import numpy as np
        from carmaker import arches
        tri = self.bare()
        for up in ('z', 'y', '-y', '-z', 'x', '-x'):
            for front in ('-y', '+y', '+x', '-x'):
                ways = arches.turned(np.eye(3).reshape(3, 1, 3), up, front).reshape(3, 3)      # where each axis of the file goes
                lying = tri @ np.linalg.inv(ways)
                got, sure = arches.guess(arches.turned(lying, up, front))
                self.assertTrue(sure, (up, front))
                for k, want in dict(front=1.25, rear=-1.3, side=0.85, mid=0).items():
                    self.assertAlmostEqual(got[k], want, delta=0.17 if k == 'side' else 0.03, msg=(up, front, k))
                self.assertTrue(0.24 < got['radius'] < 0.36 and 0.2 < got['height'] < 0.4, got)

    def bare_project(self):
        p = self.make([o for o in car() if o['name'] in ('shell', 'front lights', 'rear lights')])
        self.glb(p.dir / 'work/view.glb', self.bare())
        return p

    def test_a_car_without_wheels_goes_on(self):
        p = self.bare_project()
        self.assertTrue(any(must and 'no wheels' in t for must, t in p.todo()['parts']))
        with self.assertRaises(pj.ProjectError):        # "wheels" of nothing must not reach carkit
            p.app['wheels_put'] = True; p.plan_wheels()
        p.app['wheels_put'] = False
        p.change({'axles': 'guess'})
        self.assertFalse(any(must for must, _ in p.todo()['parts']))
        parts = p.car_toml()['source']['parts']
        for n in pj.STAND_INS:
            self.assertTrue(re.search(parts['tyres'], n) and re.search(parts['wheels'], n))
        self.assertEqual(parts['rim'], '')
        self.assertTrue(p.plan_wheels())
        a = dict(p.app['axles'])
        p.change({'set': {'source.front': '+y'}})       # turned round: they stay in their arches
        self.assertAlmostEqual(p.app['axles']['front'], -a['rear']); self.assertAlmostEqual(p.app['axles']['rear'], -a['front'])
        key = p.shape_key()
        p.change({'axles': {**p.app['axles'], 'radius': 0.33}})
        self.assertNotEqual(key, p.shape_key())
        self.assertEqual(pj.Project(p.dir).app['axles'], p.app['axles'])
        for bad in ({**a, 'front': a['rear']}, {**a, 'radius': 0}, {**a, 'mid': None}, {**a, 'side': float('nan')}, {}):
            with self.assertRaises(pj.ProjectError):
                p.change({'axles': bad})
        p.change({'axles': None})
        self.assertTrue(any(must for must, _ in p.todo()['parts']))

    def test_a_wheel_model_takes_the_rims_place(self):
        p = self.make(); (self.tmp / 'w.glb').write_bytes(b'glTF')
        before = p.shape_key()
        want = p.plan_wheel({'file': str(self.tmp / 'w.glb')})
        self.assertEqual(want, dict(file='references/wheel/w.glb', tyre=None, flip=False))
        (p.dir / 'work/wheel.glb').write_bytes(b'one')
        row = lambda i, was, base=(0.5, 0.5, 0.5, 1): dict(name=f'own_wheel_{i}', was=was, base=list(base), textured=False)
        (p.dir / 'work/wheel.json').write_text(json.dumps(dict(materials=[row(1, 'Alu'), row(2, 'Nuts', (0, 0, 0, 1))], tyre='name', cut=None, tris=10)))
        p.take_wheel(want)
        self.assertEqual([m['role'] for m in p.app['wheel']['materials']], ['chrome', 'plain'])
        p.change({'wheel': {'credit': 'Bob; (CC BY)', 'materials': {'own_wheel_2': {'color': '#112233'}}}})
        d = p.car_toml()
        self.assertTrue(re.search(d['source']['parts']['rim'], pj.OWN_RIM)); self.assertFalse(re.search(d['source']['parts']['rim'], 'rim0'))
        self.assertTrue(re.search(d['source']['parts']['wheels'], 'rim0'))      # the model's own rims still come off
        first = next(r for r in d['materials'] if re.search(r['match'], 'rim/own_wheel_2'))
        self.assertEqual((first['name'], first['color']), ('trim_part_w2', '#112233'))
        self.assertIn('wheels by Bob, (CC BY)', d['credits']['author'])
        self.assertNotEqual(before, p.shape_key())
        # other wishes for the same model keep the colours; its best cut becomes the slider's place
        (p.dir / 'work/wheel.json').write_text(json.dumps(dict(materials=[row(1, 'Nuts', (0, 0, 0, 1))], tyre='cut', cut=0.71, tris=5)))
        p.take_wheel(p.plan_wheel({'tyre': 'best'}))
        self.assertEqual((p.app['wheel']['tyre'], p.app['wheel']['materials'][0]['color']), (0.71, '#112233'))
        with self.assertRaises(pj.ProjectError):
            p.plan_wheel({'tyre': 2})
        self.assertEqual(pj.Project(p.dir).app['wheel'], p.app['wheel'])
        p.change({'wheel': None})
        self.assertEqual(p.shape_key(), before)

    def test_see_through_paint_without_a_picture_is_made_solid(self):
        # Blender: 'Object "..." is not enabled for rendering'
        p = self.make(); m = p.inspection['materials']['carpaint']
        rule = lambda: next(r for r in p.material_rules() if re.search(r['match'], 'shell/carpaint'))
        self.assertNotIn('alpha', rule())
        m['blend'] = 'BLENDED'
        self.assertEqual(rule()['alpha'], 'opaque')
        m.update(textures=[dict(name='bumps')], pictured=False)
        self.assertEqual(rule()['alpha'], 'opaque')
        m['pictured'] = True
        self.assertNotIn('alpha', rule())               # its picture may have holes in it: as before
        p.change({'materials': {'carpaint': {'role': 'paint', 'flat': True}}})
        self.assertEqual(rule()['alpha'], 'opaque')


class Looks(Temp):
    TEX = 'body-shell-002-0123456789abcdef.png'

    def painted(self, p, tex=None):
        from PIL import Image
        d = p.dir / 'work/livery-template'; d.mkdir(parents=True, exist_ok=True)
        for f in d.iterdir():
            f.unlink()
        Image.new('RGB', (64, 32), '#888888').save(d / (tex or self.TEX))
        Image.new('RGB', (150, 70), '#1030c0').save(self.tmp / 'mine.png')
        return str(self.tmp / 'mine.png')

    def packed(self, p, car='[car]\nlabel = x\n\n[dealer]\nfor_sale = yes\n'):
        k = p.doc['project']; (p.dir / 'dist').mkdir(exist_ok=True)
        for g in ('gt3r', 'gt4r'):
            m = p.dir / g / k['mod']; (m / 'cars').mkdir(parents=True)
            (m / 'cars' / f'{k["label"]}.ini').write_text(car, encoding='utf-8'); (m / 'mod.ini').write_text(f'[mod]\nname = {k["title"]}\n', encoding='utf-8'); (m / 'README.txt').write_text(k['title'], encoding='utf-8')
            (p.dir / 'dist' / f'x_{g.upper()}.zip').write_bytes(b'')

    def test_a_dds_skin_loses_its_shine_map(self):
        from PIL import Image
        from carmaker import looks
        f = self.tmp / 'Car Body.dds'
        Image.new('RGBA', (16, 16), (200, 30, 30, 40)).save(f, 'DDS', pixel_format='DXT5')
        to = looks.bring_picture(self.tmp / 'home', f, 'works')
        self.assertEqual((to, looks.bring_picture(self.tmp / 'home', f, 'works')), ('liveries/works/car_body.png',) * 2)
        with Image.open(self.tmp / 'home' / to) as im:
            self.assertEqual((im.format, im.mode), ('PNG', 'RGB')); self.assertGreater(im.getpixel((3, 3))[0], 190)
        for bad in (b'DDS ' + b'\0' * 200, f.read_bytes()[:140]):
            f.write_bytes(bad)
            with self.assertRaises(pj.ProjectError):
                looks.bring_picture(self.tmp / 'home', f, 'works')

    def test_paint_with_a_new_layout_is_told(self):
        p = self.make()
        mats = p.inspection['materials']
        self.assertEqual(p.new_layouts(), [dict(material='carpaint', part=None, kept=False)])      # no picture in the model
        mats['carpaint']['pictured'] = True
        self.assertEqual(p.new_layouts(), [])
        for pick, told in ((dict(role='paint', flat=True), 1), (dict(role='paint', color='#112233'), 1), (dict(role='livery', color='#112233'), 1), (dict(role='livery'), 0), (dict(role='plain', color='#112233'), 0)):
            p.change({'materials': {'carpaint': pick}})
            self.assertEqual([x['kept'] for x in p.new_layouts()], [True] * told, pick)
        p.change({'only_part': {'shell': dict(role='paint', flat=True)}})
        self.assertEqual(p.new_layouts(), [dict(material='carpaint', part='shell', kept=True)])
        p.change({'parts': {'shell': 'delete'}})
        self.assertEqual(p.new_layouts(), [])

    def test_a_livery_goes_into_both_mods(self):
        import zipfile
        from PIL import Image
        from carmaker import looks
        p = self.make(); f = self.painted(p); self.packed(p)
        with self.assertRaises(pj.ProjectError):
            p.change_looks({'add': ' '})
        p.change_looks({'add': 'Works = 75'})
        self.assertEqual([(x['key'], x['name']) for x in p.app['liveries']], [('works_75', 'Works - 75')])
        self.assertTrue(any(must for must, _ in p.todo()['looks']))
        for bad in ({'pictures': {'../x.png': f}}, {'pictures': {self.TEX: str(p.dir / 'car.toml')}}):
            with self.assertRaises(pj.ProjectError):
                p.change_looks({'livery': 'works_75', **bad})
        p.change_looks({'livery': 'works_75', 'pictures': {self.TEX: f}, 'chip': '#112233 and #445566', 'name': 'Works 76', 'paint': 99})
        self.assertEqual(p.todo()['looks'], []); self.assertEqual(p.app['liveries'][0]['paint'], len(p.doc.get('paints', {})) - 1 if p.doc.get('paints') else 0)
        # the body was converted again: the texture has another key, and the livery still finds it
        now = self.TEX.replace('0123456789abcdef', 'fedcba9876543210'); self.painted(p, now)
        self.assertEqual(looks.add_liveries(p), []); looks.zip_again(p)
        label, mod = p.doc['project']['label'], p.doc['project']['mod']
        for g, model in (('GT3R', 'mod:' + label), ('GT4R', label)):
            with zipfile.ZipFile(p.dir / f'dist/x_{g}.zip') as z:
                at = f'{mod}/liveries/{label}_works_75/'
                text = z.read(at + 'livery.ini').decode()
                self.assertIn(f'model = {model}\n', text); self.assertIn('name = Works 76\n', text)
                self.assertEqual('chip = #112233, #445566' in text, g == 'GT4R')
                with z.open(at + now) as h, Image.open(h) as im:
                    self.assertEqual((im.size, im.mode), ((128, 64), 'RGB'))
        self.painted(p, 'body-roof-001-0123456789abcdee.png')
        self.assertEqual(len(looks.add_liveries(p)), 1)     # said, not dropped in silence

    def test_a_kit_is_a_project_of_its_own_in_one_mod(self):
        import zipfile
        from carmaker import looks
        p = self.make(); key = p.shape_key()
        kit = p.start_kit('Kit B')
        a, b = p.doc['project'], kit.doc['project']
        for k in ('mod', 'label', 'model'):
            self.assertNotEqual(a[k], b[k])
        self.assertEqual(p.shape_key(), key); self.assertFalse(kit.converted()); self.assertEqual(kit.app['kit_of']['title'], a['title'])
        self.assertEqual([k['name'] for k in p.app['kits']], ['Kit B'])
        for wrong in (lambda: p.start_kit('kit b'), lambda: kit.start_kit('C'), lambda: kit.change_looks({'kits': [{'dir': str(p.dir)}]}),
                      lambda: p.change_looks({'kits': [{'dir': str(p.dir)}]}), lambda: p.change_looks({'kits': p.app['kits'] * 2})):
            with self.assertRaises(pj.ProjectError):
                wrong()
        self.packed(p); self.packed(kit); p.change_looks({'stock_name': 'Plain'})
        w = kit.dir / 'gt4r' / (b['mod'] + '_wheels'); (w / 'wheels').mkdir(parents=True); (w / 'wheels/r.ini').write_text('r', encoding='utf-8'); (w / 'mod.ini').write_text(b['title'] + ' rims', encoding='utf-8')
        looks.add_kits(p, [(kit, 'Kit B')]); looks.zip_again(p)
        with zipfile.ZipFile(p.dir / 'dist/x_GT4R.zip') as z:
            text = z.read(f'{a["mod"]}/cars/{b["label"]}.ini').decode()
            self.assertIn(f'[dealer]\nkit_of = {a["label"]}\nkit = Kit B\nfor_sale', text)
            self.assertIn('kit = Plain\n', z.read(f'{a["mod"]}/cars/{a["label"]}.ini').decode())
            self.assertIn(f'{a["mod"]}_wheels/wheels/r.ini', z.namelist()); self.assertEqual(z.read(f'{a["mod"]}_wheels/mod.ini').decode(), a['title'] + ' rims')
        with zipfile.ZipFile(p.dir / 'dist/x_GT3R.zip') as z:
            self.assertNotIn('kit_of', z.read(f'{a["mod"]}/cars/{b["label"]}.ini').decode())
        self.assertFalse(kit.built())
        (kit.dir / 'work/built.json').write_text(json.dumps({'key': looks.built_key(kit)}), encoding='utf-8'); self.assertTrue(kit.built())
        kit.change({'set': {'body.weight_kg': 999}}); self.assertFalse(kit.built())
        (kit.dir / 'car.toml').unlink()
        self.assertTrue(any(must for must, _ in p.todo()['looks']))

    def test_another_cars_engine_sound(self):
        p = self.make()
        p.app['sound_like'] = {'gt4r': {'id': 47906, 'name': 'RX-8'}}; p.save()
        d = tomllib.loads((p.dir / 'car.toml').read_text(encoding='utf-8'))
        self.assertEqual(d['gt4r']['powertrain']['sound_id'], 47906); self.assertNotIn('sound_id', d.get('gt3r', {}).get('powertrain', {}))
        self.assertEqual(pj.Project(p.dir).app['sound_like'], p.app['sound_like'])
        p.app['sounds'] = {'engine': [{'file': 'sounds/engine/a.wav', 'rpm': 1000}]}       # their own loops win
        self.assertNotIn('sound_id', p.car_toml().get('gt4r', {}).get('powertrain', {}))


def png(im, **kw):
    import io
    b = io.BytesIO(); im.save(b, 'PNG', **kw)
    return b.getvalue()


def body_glb(pictures, uvs, materials=None):
    """A .glb with one square for each picture (None: no texture), each at its own place on it."""
    doc = dict(asset={'version': '2.0'}, scene=0, scenes=[{'nodes': [0]}], nodes=[{'mesh': 0}], buffers=[{}], bufferViews=[], accessors=[], images=[], textures=[], materials=[],
               meshes=[{'primitives': []}])
    data = b''

    def view(b):
        nonlocal data
        data += b'\0' * (-len(data) % 4)
        doc['bufferViews'].append(dict(buffer=0, byteOffset=len(data), byteLength=len(b))); data += b
        return len(doc['bufferViews']) - 1

    def floats(rows, kind):
        doc['accessors'].append(dict(bufferView=view(b''.join(struct.pack(f'<{len(r)}f', *r) for r in rows)), componentType=5126, type=kind, count=len(rows)))
        return len(doc['accessors']) - 1
    for i, (pic, uv) in enumerate(zip(pictures, uvs)):
        mat = dict(name=(materials or {}).get(i, f'livery{i}'), pbrMetallicRoughness={})
        if pic:
            doc['images'].append(dict(name=pic[0], mimeType='image/png', bufferView=view(pic[1]))); doc['textures'].append(dict(source=len(doc['images']) - 1))
            mat['pbrMetallicRoughness']['baseColorTexture'] = dict(index=len(doc['textures']) - 1)
        doc['materials'].append(mat)
        doc['meshes'][0]['primitives'].append(dict(material=i, attributes=dict(POSITION=floats([(u, v, i) for u, v in uv], 'VEC3'), TEXCOORD_0=floats(uv, 'VEC2'))))
    doc['buffers'][0]['byteLength'] = len(data)
    j = json.dumps(doc).encode(); j += b' ' * (-len(j) % 4); data += b'\0' * (-len(data) % 4)
    return struct.pack('<4sIIII', b'glTF', 2, 28 + len(j) + len(data), len(j), 0x4E4F534A) + j + struct.pack('<II', len(data), 0x004E4942) + data


class FinishedMods(Temp):
    """A mod that was made elsewhere, and gets liveries."""
    BODY = [(x / 40 + a, y / 40 + b) for x in range(20) for y in range(20) for a, b in ((0, 0), (0.02, 0), (0, 0.02))]
    TRIM = [(0.5 + u / 2, v) for u, v in BODY]

    def picture(self, colour, size=(64, 32)):
        from PIL import Image
        im = Image.new('RGB', size, colour); im.putpixel((3, 5), (1, 2, 3))
        return im

    def car(self, mod, label, body, trim='#333333', names=('ute_skin.png', 'trim'), uvs=None, more=''):
        root = self.tmp / 'src' / mod
        for d in ('cars', 'models'):
            (root / d).mkdir(parents=True, exist_ok=True)
        (root / 'mod.ini').write_text('[mod]\nname = V8\n')
        (root / 'cars' / f'{label}.ini').write_text(f'[car]\nlabel = {label}   ; its id\nname = {label} racer\ncategory = racing\n[model]\nfile = Models/{label}.glb\n{more}')
        (root / 'models' / f'{label}.glb').write_bytes(body_glb([(names[0], png(self.picture(body))), (names[1], png(self.picture(trim, (16, 16))))], uvs or (self.BODY, self.TRIM)))
        return root

    def zip(self, name, *roots):
        with zipfile.ZipFile(self.tmp / name, 'w') as z:
            for r in dict.fromkeys(roots):
                for f in r.rglob('*'):
                    if f.is_file():
                        z.write(f, f'{r.name}/{f.relative_to(r).as_posix()}')
        return self.tmp / name

    def open(self, *cars):
        m = finished.Finished.create(self.tmp / 'projects', self.zip('V8 Pack (final).zip', *cars)); m.read()
        return m

    def test_keys_are_the_games_own(self):
        import numpy as np
        # by hand from texture_pack.cpp's key_of: one white and one half-clear red texel
        self.assertEqual(glbtex.key_of(np.full((1, 1, 4), 255, 'u1')), self.slow(1, 1, [0xFFFFFFFF]))
        self.assertEqual(glbtex.key_of(np.array([[[255, 0, 0, 128], [1, 2, 3, 4]]], 'u1')), self.slow(2, 1, [0x800000FF, 0x04030201]))

    @staticmethod
    def slow(w, h, texels):
        m = 2 ** 64; k = 14695981039346656037
        for x in [w, h] + texels:
            k = (k ^ x) * 1099511628211 % m
        k = (k ^ k // 2 ** 30) * 0xBF58476D1CE4E5B9 % m; k = (k ^ k // 2 ** 27) * 0x94D049BB133111EB % m
        return '%016x' % (k ^ k // 2 ** 31)

    def test_pictures_as_the_games_decode_them(self):
        from PIL import Image
        im = self.picture('#ff0000')
        rows, _ = glbtex.textures(body_glb([('a', png(im)), ('b', png(im.convert('RGBA'))), ('c', png(im.quantize(8)))], [self.BODY] * 3))
        self.assertEqual(len(rows), 1)      # the same pixels are the same texture, however they are stored
        rows, _ = glbtex.textures(body_glb([('a', png(im, transparency=(255, 0, 0)))], [self.BODY]))
        self.assertEqual(int(rows[0]['alpha'].min()), 255)      # the games take a clear colour from palettes only
        rows, foreign = glbtex.textures(body_glb([None, None], [self.BODY] * 2, {0: 'CarPaint', 1: 'trim'}), '#102030')
        self.assertEqual([(r['name'], r['paint'], r['blank'], r['pixels'][0, 0].tolist()) for r in rows], [('CarPaint', True, True, [16, 32, 48])])
        with self.assertRaises(glbtex.GlbError):
            glbtex.textures(body_glb([('a', png(Image.new('I;16', (4, 4))))], [self.BODY]))
        good = body_glb([('a', png(im))], [self.BODY])
        for bad in (b'', b'glTF', good[:-40], good.replace(b'"VEC2"', b'"VEC9"'), good.replace(b'"count": 1200', b'"count": 9999')):
            with self.assertRaises(glbtex.GlbError):
                glbtex.textures(bad)

    def test_other_cars_become_liveries(self):
        from PIL import Image
        # the same car again, saved under other names; and one whose body is laid out in another way
        m = self.open(self.car('v8', 'ute_1', '#ff0000'), self.car('v8', 'ute_2', '#0000ff', names=('tex_0', 'x')), self.car('v8', 'van', '#00ff00', names=('a', 'b'), uvs=(self.TRIM[:30], self.TRIM[:30])))
        self.assertEqual([m.app['game'], m.app['zip'], len(m.app['textures']['ute_1']['files'])], ['gt4r', 'V8 Pack (final).zip', 2])
        said = m.take('ute_1', ['ute_2', 'van'], False, 'Ann')
        self.assertIn('laid out differently', said[0])
        x, = m.app['liveries']
        self.assertEqual((x['name'], len(x['pictures']), x['doubt'], x['author']), ('ute_2 racer', 1, [], 'Ann'))     # the trim is the same on both
        with self.assertRaises(pj.ProjectError):
            m.change({'left_out': ['ute_1']})
        m.change({'left_out': ['ute_2'], 'livery': x['key'], 'name': 'Blue 2', 'chip': '#0000ff'})
        with zipfile.ZipFile(m.build()) as z:
            names = z.namelist()
            self.assertEqual({n for n in names if n.endswith(('.glb', 'mod.ini')) or '/cars/' in n}, {'v8/mod.ini', 'v8/cars/ute_1.ini', 'v8/cars/van.ini', 'v8/models/ute_1.glb', 'v8/models/van.glb'})
            at = 'v8/liveries/ute_1_ute_2_racer/'
            self.assertEqual(z.read(at + 'livery.ini').decode(), '[livery]\nname = Blue 2\nauthor = Ann\nmodel = ute_1\npaint = 0\nchip = #0000ff\n')
            pic = next(n for n in names if n.startswith(at) and n.endswith('.png'))
            key = next(t['key'] for t in glbtex.textures(z.read('v8/models/ute_1.glb'))[0] if t['name'] == 'ute_skin.png')
            self.assertTrue(pic.endswith(f'-{key}.png'))
            with z.open(pic) as f:
                self.assertEqual(Image.open(f).convert('RGB').getpixel((9, 9)), (0, 0, 255))
        self.assertTrue((m.dir / 'mod/v8/cars/ute_2.ini').is_file())      # the mod as it came is not touched
        m.change({'game': 'gt3r'})
        with zipfile.ZipFile(m.build()) as z:
            self.assertIn('model = mod:ute_1\npaint = 0\n', z.read(at + 'livery.ini').decode()); self.assertNotIn(b'chip', z.read(at + 'livery.ini'))
        # a built mod can be imported again: its livery is there and stays, and a new one does not take its folder
        again = finished.Finished.create(self.tmp / 'projects', m.dir / 'dist/V8 Pack (final).zip'); again.read()
        self.assertEqual(again.own_liveries('ute_1'), ['Blue 2'])
        self.assertNotEqual(again.add('ute_1', 'ute 2 racer')['key'], 'ute_2_racer')

    def test_from_another_mod_and_by_hand(self):
        m = self.open(self.car('one', 'ute_1', '#ff0000'))
        other = self.zip('other.zip', self.car('two', 'ute_9', '#ffff00'))
        self.assertEqual([c['label'] for c in m.others(other)], ['ute_9'])
        self.assertEqual(m.take('ute_1', ['ute_9'], True), [])
        self.picture('#123456').save(self.tmp / 'mine.png')
        tex = m.app['textures']['ute_1']['files'][0]['file']
        m.change({'car': 'ute_1', 'add': 'By hand'})
        self.assertIn('By hand', m.todo()[0])
        with self.assertRaises(pj.ProjectError):
            m.change({'livery': 'by_hand', 'pictures': {'../x.png': str(self.tmp / 'mine.png')}})
        m.change({'livery': 'by_hand', 'pictures': {tex: str(self.tmp / 'mine.png')}})
        m = finished.Finished(m.dir)
        self.assertEqual((m.todo(), len(m.app['liveries'])), ([], 2))
        m.build(); self.assertTrue(m.view()['zip']['fresh'])

    def test_everything_of_a_finished_car_can_change(self):
        from PIL import Image
        root = self.car('v8', 'ute_1', '#ff0000', more='[paints]\n; the colours\nRed = #ff0000\n[body]\nweight_kg = 1400 ; dry\n[model]\nexhaust = 0.5 0.2 -2\n[lamps]\n'
                        'head = 0.6 0.6 2 faces 0 0 1 test 0.6 0.6 2.04 color 1 1 1 power 11 scale 0.5, -0.6 0.6 2 faces 0 0 1 test -0.6 0.6 2.04 color 1 1 1 power 11 scale 0.5, 0 1 2 faces 0 0 1 color 1 1 1 power 3 flash 1 2\n[odd]\nkeep = me\n')
        m = self.open(root)
        f = m.cars['ute_1']['ini']; came = f.read_bytes()
        e = m.edit_view()
        self.assertEqual((len(e['lamps']), e['lamps'][0]['at'], 'raw' in e['lamps'][1], e['exhausts'][0]['at']), (2, [[0.6, 0.6, 2.0]], True, [0.5, 0.2, -2.0]))
        m.change({'edit': {'set': {'body.weight_kg': 1310, 'powertrain.layout': '3 rotor', 'powertrain.displacement': '654x3cc', 'tires.front': '245/40 zr18', 'powertrain.power_ps': 500, 'mod.version': '1.2'},
                           'paints': [{'name': 'Red', 'color': '#aa0000'}, {'name': 'Blue', 'color': '#0000ff'}], 'lamps': e['lamps']}})
        text = f.read_text()
        for line in ('weight_kg = 1310   ; dry', 'layout = 3 rotor', 'displacement = 654x3cc', 'front = 245/40R18', 'power_ps = 500', 'keep = me', 'Blue = #0000ff', 'flash 1 2', 'label = ute_1   ; its id'):
            self.assertIn(line, text)
        self.assertEqual(text.count('-0.600 0.600 2.000'), 1)
        for bad in ({'set': {'car.label': 'x'}}, {'set': {'body.weight_kg': 'heavy'}}, {'set': {'tires.rear': '243/40R18'}}, {'set': {'car.name': 'Ute #7'}}, {'set': {'car.donor': ''}}, {'paints': []}):
            with self.assertRaises(pj.ProjectError):
                m.change({'edit': bad})
        self.assertEqual(f.read_text(), text)
        q = m.edit_view()['tuning']['parts']
        m.change({'edit': {'tuning': {'parts': {**q, 'stock': ['nat_2', 'tbk_3', 'spc_on'], 'shop': 'only', 'sold': ['tbk_1', 'nat_1'], 'prices': {'tbk_1': '9000'}, 'donor': 'rx8_03'},
                                      'suspension': {'all': False, 'spring_f': {'value': 8.5}, 'ride_r': {'least': 80, 'most': 120, 'value': 100}, 'bar_f': dict(value=3, steps=7, least=10, most=60)}}}})
        doc = finished.read_ini(f)
        self.assertEqual((doc['parts'], doc['parts.prices']), ({'stock': 'nat_2, tbk_3, spc_on', 'shop': 'nat_1, tbk_1', 'donor': 'rx8_03'}, {'tbk_1': '9000'}))
        self.assertEqual({k: doc['raw.suspension'][k] for k in ('0x34', '0x36', '0x06:u16', '0x0a:u16', '0x69')}, {'0x34': '85', '0x36': '85', '0x06:u16': '80', '0x0a:u16': '100', '0x69': '3'})
        back = m.edit_view()['tuning']['suspension']
        self.assertEqual((back['spring_f'], back['ride_r']['most'], back['bar_f']['value']), ({'least': None, 'most': None, 'value': 8.5}, 120, 3))
        m.change({'edit': {'materials': {'livery0': {'role': 'glass', 'alpha': 0.3, 'color': '#102030'}}}})
        mat = glbtex.head(m.cars['ute_1']['models'][0])['materials'][0]
        self.assertTrue(mat['name'].startswith('window_glass')); self.assertEqual((mat['alphaMode'], mat['pbrMetallicRoughness']['baseColorFactor'][3], 'baseColorTexture' in mat['pbrMetallicRoughness']), ('BLEND', 0.3, False))
        self.assertEqual(m.edit_view()['materials'][0]['name'][:6], 'livery')
        Image.new('RGB', (300, 300), 'red').save(self.tmp / 'p.jpg')
        m.change({'edit': {'picture': {'kind': 'picture', 'file': str(self.tmp / 'p.jpg')}}})
        with zipfile.ZipFile(m.build()) as z:
            self.assertIn('version = 1.2', z.read('v8/mod.ini').decode()); self.assertIn('v8/images/ute_1_picture_new.png', z.namelist())
        m.change({'edit': {'undo': True}})
        self.assertEqual((f.read_bytes(), m.changed()), (came, ['v8/mod.ini']))

    def test_jpeg_textures_become_png(self):
        import io
        from PIL import Image
        root = self.car('v8', 'ute_1', '#ff0000')
        b = io.BytesIO(); Image.new('RGB', (64, 32), (200, 30, 30)).save(b, 'JPEG')
        glb = body_glb([('skin', b.getvalue()), ('trim', png(self.picture('#333333')))], (self.BODY, self.TRIM), {0: 'car paint'})
        (root / 'models/ute_1.glb').write_bytes(glb.replace(b'"image/png"', b'"image/jpeg"', 1)[:0] or self.jpeg(glb))
        m = self.open(root)
        self.assertEqual(m.edit_view()['unread'], 1)
        m.to_png()
        self.assertEqual((m.edit_view()['unread'], [t['name'] for t in m.app['textures']['ute_1']['files']]), (0, ['skin', 'trim']))
        rows, foreign = glbtex.textures(m.cars['ute_1']['models'][0].read_bytes())
        self.assertEqual((foreign, [r['pixels'].shape[:2] for r in rows]), (0, [(32, 64), (32, 64)]))

    @staticmethod
    def jpeg(glb):
        n = struct.unpack('<I', glb[12:16])[0]
        d = json.loads(glb[20:20 + n]); d['images'][0]['mimeType'] = 'image/jpeg'
        j = json.dumps(d).encode(); j += b' ' * (-len(j) % 4)
        return struct.pack('<4sIIII', b'glTF', 2, 20 + len(j) + len(glb) - 20 - n, len(j), 0x4E4F534A) + j + glb[20 + n:]

    def test_ini_files_keep_what_is_not_changed(self):
        t = '; top\r\n[car]\r\nname = A;B  ; note\r\n\r\n[model]\r\na = 1\r\n[model]\r\nb = 2'
        self.assertEqual(inifile.read(t.encode())['car'], {'name': 'A;B'})
        new = inifile.put(inifile.put(t, 'car', {'name': 'C', 'year': 5}), 'new', {'x': 1})
        self.assertEqual(new, '; top\r\n[car]\r\nname = C   ; note\r\nyear = 5\r\n\r\n[model]\r\na = 1\r\n[model]\r\nb = 2\r\n\r\n[new]\r\nx = 1\r\n')
        self.assertEqual(inifile.put(t, 'model', {'a': None}).count('a = 1'), 0)
        self.assertEqual(inifile.whole('[a]\nx = 1\n[b]\ny = 2\n', 'a', []), '[b]\ny = 2\n')

    def test_a_projects_parts_reach_carkit(self):
        p = self.make()
        v = p.view()['tuning']
        p.change({'tuning': {'parts': {**v['parts'], 'stock': ['spc_on'], 'shop': 'plus', 'sold': ['tbk_2'], 'prices': {'tbk_2': 5000}}, 'suspension': {'all': True, 'camber_f': dict(value=1.5, least=0, most=6)}},
                  'set': {'powertrain.layout': '2 rotor', 'tires.front': '225/45ZR17'}})
        doc = tomllib.loads((p.dir / 'car.toml').read_text())
        self.assertEqual((doc['gt4r']['parts'], doc['gt4r']['parts.prices'], doc['gt4r']['raw.SUSPENSION.all'], doc['powertrain']['layout'], doc['tires']['front']),
                         ({'stock': 'spc_on', 'shop': 'all, tbk_2'}, {'tbk_2': 5000}, {'0x0F': 0, '0x10': 60, '0x11': 15}, '2 rotor', '225/45R17'))
        self.assertEqual(pj.Project(p.dir).view()['tuning']['parts']['sold'], ['tbk_2'])
        for bad in ({'parts': {'stock': ['tbk_1', 'tbk_2']}}, {'suspension': {'all': True, 'spring_f': {'value': 5}}}, {'suspension': {'spring_f': {'value': 99}}}):
            with self.assertRaises(pj.ProjectError):
                p.change({'tuning': bad})

    def test_on_a_phone_the_mod_goes_to_downloads(self):
        from unittest import mock
        from carmaker import settings
        m = self.open(self.car('one', 'ute_1', '#ff0000')); m.change({'edit': {'set': {'car.year': 1999}}})
        (self.tmp / 'storage/shared/Download').mkdir(parents=True)
        self.assertIsNone(settings.share([]))
        with mock.patch.dict(os.environ, {'PREFIX': '/data/data/com.termux/files/usr', 'HOME': str(self.tmp), 'USERPROFILE': str(self.tmp)}):
            job = jobs.Job('mod_build', m).start(); job.thread.join(20)
            self.assertEqual((job.state, job.error), ('done', ''))
            self.assertEqual(Path(server.App().browse({})['path']).name, 'Download')
        self.assertEqual([f.name for f in (self.tmp / 'storage/shared/Download/CarModMaker').iterdir()], ['V8 Pack (final).zip'])

    def test_a_phone_tries_both_ways_to_open_the_page(self):
        from unittest import mock
        for opens, runs in (('termux-open-url', 1), ('termux-open', 2), (None, 2)):
            seen, ran = threading.Event(), []

            def run(cmd, **_):
                ran.append(cmd)
                if cmd[0] == opens:
                    seen.set()
            with mock.patch('shutil.which', lambda n: n), mock.patch.object(server.subprocess, 'run', run), mock.patch('builtins.print') as said:
                server.open_on_phone('http://x', seen, 0.01)
            self.assertEqual((len(ran), said.called), (runs, opens is None))

    def test_what_cannot_be_imported(self):
        (self.tmp / 'x.zip').write_bytes(b'no'); (self.tmp / 'x.rar').write_bytes(b'no'); (self.tmp / 'empty').mkdir()
        shell = self.car('shell', 'shell_1', '#ff0000'); (shell / 'cars/shell_1.ini').write_text('[car]\nlabel = shell_1\ndonor = x\n')
        twice = [self.car(n, 'ute_1', '#ff0000') for n in ('gt3', 'gt4')]
        for src, word in ((self.tmp / 'x.zip', 'opened'), (self.tmp / 'x.rar', '.zip'), (self.tmp / 'empty', 'cars'), (self.tmp, 'cars'), (self.zip('t.zip', *twice), 'twice'), ('', 'Choose')):
            with self.assertRaisesRegex(pj.ProjectError, word):
                finished.Finished.create(self.tmp / 'projects', src)
        self.assertEqual(list((self.tmp / 'projects').iterdir()) if (self.tmp / 'projects').exists() else [], [])
        # a model outside the mod is not read
        away = self.car('away', 'ute_1', '#ff0000'); (away / 'cars/ute_1.ini').write_text('[car]\nlabel = ute_1\n[model]\nfile = ../../../secret.glb\n')
        self.assertIn('missing', next(iter(finished.Finished.create(self.tmp / 'projects', away).cars.values()))['problem'])


class Lamps(unittest.TestCase):
    def test_round_trip(self):
        lamps = {'head': [dict(at=[[0.5, 0.6, 1.9]], faces=[0, 0, 1], color=[1, 1, 1], power=12, scale=0.6)],
                 'tail': [dict(at=[[0.6, 0.7, -1.9]], faces=[0, 0, -1], color=[1, 0, 0], power=4, scale=0.5), dict(at=[[0.7, 0.5, 1.9]], color=[1, 1, 1], power=4, scale=0.4, glow=True)],
                 'brake': [dict(at=[[0.6, 0.7, -1.9]], faces=[0, 0, -1], color=[1, 0, 0], power=5, scale=0.9, fade=True)]}
        entries = pj.lamps_from_toml(lamps)
        self.assertEqual([e['kind'] for e in entries], ['head', 'rear', 'drl'])
        self.assertEqual(pj.lamps_to_toml(entries), lamps)

    def test_carkit_takes_them(self):
        import carkit
        made = pj.lamps_to_toml([pj.clean_lamp(dict(kind=k, at=[[0.5, 0.6, 1.9]], faces=[0, 0, 1])) for k in pj.LAMP_KINDS])
        self.assertEqual(set(carkit.lamp_lines(made)), {'head', 'tail', 'brake'})

    def test_exhausts(self):
        text = '0.4 0.3 -2.1, -0.4 0.3 -2.1 -0.6 0 -0.8'
        pipes = pj.exhausts_from_text(text)
        self.assertEqual([p['dir'] for p in pipes], [[0, 0, -1], [-0.6, 0, -0.8]])
        self.assertEqual(pj.exhausts_from_text(pj.exhausts_to_text(pipes)), pipes)
        self.assertEqual((pj.exhausts_from_text(''), pj.exhausts_from_text('1 2'), pj.exhausts_from_text('a b c')), ([], None, None))
        for bad in ([{}], [dict(at=[1, 2, 3], dir=[0, 0, 0])], [dict(at=[1, 2, float('nan')], dir=[0, 0, 1])], pipes * 9, 'x'):
            with self.assertRaises(pj.ProjectError):
                pj.exhausts_to_text(bad)

    def test_bad_place(self):
        for at in ([], [[1, 2]], [[1, 2, 'x']], [[1, 2, float('nan')]], None):
            with self.assertRaises(pj.ProjectError):
                pj.clean_lamp(dict(kind='head', at=at))

    def test_headlamps_at_the_back(self):
        lamp = lambda kind, z: pj.clean_lamp(dict(kind=kind, at=[[0.6, 0.7, z]]))
        self.assertEqual([(x['kind'], x['at'][0][2]) for x in jobs.sort_lamps([lamp('head', -1.8), lamp('head', 1.9), lamp('rear', -1.79)])], [('head', 1.9), ('rear', -1.79)])
        self.assertEqual([x['kind'] for x in jobs.sort_lamps([lamp('head', -1.8)])], ['rear'])

    def test_lamps_come_out_to_the_glass(self):
        import numpy as np
        from carmaker import lampfit
        pane = lambda z: [[[0, 0, z], [1, 0, z], [1, 1, z]], [[0, 0, z], [1, 1, z], [0, 1, z]]]
        tri = np.array(pane(1.82) + pane(1.9) + pane(3.0) + pane(-2.0), float)      # a reflector, its glass, something far ahead, the rear glass
        lamp = lambda kind, x, z, **more: pj.clean_lamp(dict(kind=kind, at=[[x, 0.6, z]], faces=[0.3, 0.2, 0.9], **more))
        got = lampfit.fit([lamp('head', 0.5, 1.82), lamp('head', 0.53, 1.81), lamp('head', 0.3, 1.82), lamp('rear', 0.5, -1.95, brake={'at': [[0.5, 0.6, -1.95]], 'scale': 0.7}),
                           lamp('head', 1.5, 1.82), dict(kind='head', raw='1 2 3')], tri)
        self.assertEqual([x['at'][0] for x in got[:4]], [[0.5, 0.6, 1.905], [0.3, 0.6, 1.905], [0.5, 0.6, -2.005], [1.5, 0.6, 1.82]])
        self.assertEqual((got[0]['faces'], got[2]['faces'], got[3]['faces']), ([0, 0, 1], [0, 0, -1], [0.3, 0.2, 0.9]))
        self.assertEqual((got[2]['brake']['at'], got[2]['brake']['scale'], got[4]['raw']), ([[0.5, 0.6, -2.005]], 0.7, '1 2 3'))


@unittest.skipUnless(sys.platform.startswith('linux'), 'Linux processes')
class Stopping(unittest.TestCase):
    def test_a_child_in_a_group_of_its_own_ends_too(self):
        p = subprocess.Popen(['sh', '-c', 'timeout 60 sleep 61.5 & echo $!; wait'], stdout=subprocess.PIPE, text=True, start_new_session=True)
        child = int(p.stdout.readline())
        time.sleep(0.3)
        jobs.end_session(p.pid); p.wait(5); p.stdout.close()
        for _ in range(50):
            f = Path(f'/proc/{child}/stat')
            try:
                if f.read_text().rsplit(')', 1)[1].split()[0] == 'Z':
                    return
            except OSError:
                return
            time.sleep(0.05)
        self.fail('still running')


class Uploading(unittest.TestCase):
    """Against a small stand-in for gtmods.site on this computer. The real site is never asked."""
    def setUp(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from carmaker import site
        me = self
        self.site, self.got, self.mods, self.broken = site, [], [], threading.Event()

        class Fake(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def answer(self, code, body, cookie=None):
                data = json.dumps(body).encode()
                self.send_response(code)
                if cookie:
                    self.send_header('Set-Cookie', f'{site.COOKIE}={cookie}; Path=/; Secure; HttpOnly')
                self.send_header('Content-Length', str(len(data))); self.end_headers(); self.wfile.write(data)

            def do_GET(self):
                if self.path == '/api/v1/auth/me':
                    ok = self.headers.get('Cookie') == f'{site.COOKIE}=abc'
                    return self.answer(200 if ok else 401, {'user': {'username': 'pat'}} if ok else {'error': 'no'})
                if self.path == '/api/v1/me/submissions':
                    return self.answer(200, {'submissions': me.mods})
                found = self.path.endswith('/taken') or any(self.path.endswith(f"/{m['game']}/{m['slug']}") for m in me.mods)
                self.answer(200 if found else 404, {'name': 'X'} if found else {'error': 'none'})

            def do_POST(self):
                size = int(self.headers['Content-Length'] or 0)
                body = self.rfile.read(size)
                if len(body) < size:        # broken off: web servers drop such a request
                    me.broken.set()
                    return
                if self.path.endswith('/login'):
                    ok = json.loads(body) == {'identifier': 'pat', 'password': 'right'}
                    return self.answer(200 if ok else 401, {} if ok else {'error': 'Invalid credentials'}, 'abc' if ok else None)
                me.got.append((self.path, {k.lower(): v for k, v in self.headers.items()}, body))
                self.answer(201, {'mod_id': 5, 'version_id': 6, 'status': 'pending'})
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Fake)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.dir = tempfile.TemporaryDirectory()
        self.old = site.SITE, os.environ.get('CARMAKER_CONFIG')
        site.SITE = f'http://127.0.0.1:{self.server.server_port}'
        os.environ['CARMAKER_CONFIG'] = self.dir.name

    def tearDown(self):
        self.site.SITE = self.old[0]
        os.environ.pop('CARMAKER_CONFIG') if self.old[1] is None else os.environ.update(CARMAKER_CONFIG=self.old[1])
        self.server.shutdown(); self.server.server_close(); self.dir.cleanup()

    def test_all(self):
        site, meta = self.site, dict(name='Golf', slug='golf', version='1.0', description='d', changes='', licence='CC BY 4.0')
        z = Path(self.dir.name) / 'x.zip'; z.write_bytes(b'PK' + bytes(200000))
        pic = Path(self.dir.name) / 'x.png'; pic.write_bytes(b'\x89PNG\r\n\x1a\n123')
        with self.assertRaises(site.SiteError):
            site.upload('gt3r', z, [], meta)
        with self.assertRaisesRegex(site.SiteError, 'Invalid credentials'):
            site.login('pat', 'wrong')
        self.assertEqual((site.login('pat', 'right'), site.user()), ('pat', 'pat'))
        kept = Path(self.dir.name) / 'site-session.json'
        self.assertNotIn('right', kept.read_text())
        if os.name != 'nt':
            self.assertEqual(kept.stat().st_mode & 0o777, 0o600)
        r = site.upload('gt3r', z, [pic, pic], meta)
        self.assertEqual((r['state'], r['new'], r['address']), ('pending', True, site.SITE + '/mods/gt3r/golf'))
        path, heads, body = self.got[-1]
        n = int(heads['x-gtmods-metadata-length'])
        self.assertEqual((path, heads['x-gtmods-screenshot-length'], json.loads(body[:n])['Slug']), ('/api/v1/mods/upload', '11,11', 'golf'))
        self.assertEqual(body[n + 22:], z.read_bytes())
        self.mods.append(dict(game='gt3r', slug='golf', name='X', mod_id=5))
        self.assertFalse(site.upload('gt3r', z, [], {**meta, 'version': '1.1'})['new'])
        self.assertEqual(self.got[-1][0], '/api/v1/mods/5/versions')
        with self.assertRaisesRegex(site.SiteError, 'Somebody else'):
            site.upload('gt3r', z, [], {**meta, 'slug': 'taken'})
        sent = len(self.got)
        with self.assertRaisesRegex(site.SiteError, 'Stopped'):
            site.upload('gt4r', z, [], meta, stopped=lambda: True)
        self.assertFalse(self.broken.is_set())      # stopped before anything was sent
        share = [0]
        with self.assertRaisesRegex(site.SiteError, 'Stopped'):
            site.upload('gt4r', z, [], meta, told=lambda x: share.__setitem__(0, x), stopped=lambda: share[0] > 0.3)
        self.assertTrue(self.broken.wait(10))
        for bad in (dict(slug='A b'), dict(licence=''), dict(version='one two'), dict(name='')):
            with self.assertRaises(site.SiteError):
                site.upload('gt4r', z, [], {**meta, **bad})
        self.assertEqual(len(self.got), sent)
        site.logout()
        self.assertFalse(kept.exists())


class Donors(unittest.TestCase):
    def test_gt4_list(self):
        got = donors.parse_gt4("722 cars, Gran Turismo 4\nac_427_sc_66                 AC Cars          AC Cars 427 S/C '66                          1966   478 HP  1311 kg FR  Cr. 423,200\n"
                               "clk_gtr_race_98              Mercedes-Benz    AMG Mercedes CLK-GTR Race Car '98            1998     0 HP     0 kg --  Cr. 3,500,000 (not for sale)\n")
        self.assertEqual([(c['label'], c['maker'], c['year'], c['kg'], c['drive']) for c in got], [('ac_427_sc_66', 'AC Cars', 1966, 1311, 'FR'), ('clk_gtr_race_98', 'Mercedes-Benz', 1998, 0, '')])

    def test_driven_wheels_come_first(self):
        base = dict(maker='', year=2000, wheelbase=2500, turbo=None)
        same, near = dict(base, drive='MR', hp=300, kg=1300), dict(base, drive='FF', hp=250, kg=1250)
        self.assertLess(donors.distance(same, dict(drive='MR', hp=250, kg=1250)), donors.distance(near, dict(drive='MR', hp=250, kg=1250)))


class Server(Temp):
    def setUp(self):
        super().setUp()
        self.app = server.App()
        self.app.server = ThreadingHTTPServer(('127.0.0.1', 0), server.handler(self.app))
        threading.Thread(target=self.app.server.serve_forever, daemon=True).start()
        self.addCleanup(self.app.server.server_close); self.addCleanup(self.app.server.shutdown)
        self.url = f'http://127.0.0.1:{self.app.server.server_port}'

    def ask(self, path, body=None, **headers):
        r = urllib.request.Request(self.url + path, None if body is None else json.dumps(body).encode(), headers)
        try:
            with urllib.request.urlopen(r) as a:
                return a.status, a.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read()

    def test_only_our_page_gets_in(self):
        key = {'X-Key': self.app.key}
        self.assertEqual(self.ask('/api/state', {}, **key)[0], 200)
        self.assertEqual(self.ask('/api/state', {})[0], 403)
        self.assertEqual(self.ask('/api/state', {}, **key, Host='evil.example')[0], 403)
        self.assertEqual(self.ask('/api/server', {}, **key)[0], 403)
        self.assertEqual(self.ask('/', Host='evil.example')[0], 403)
        self.assertEqual(self.ask('/file/view')[0], 403)
        self.assertEqual(self.ask('/../server.py')[0], 404)
        self.assertEqual(self.ask('/app.js')[0], 200)

    def test_livery_workspace_and_read_only_source(self):
        key = self.app.key
        self.assertEqual(self.ask('/livery.html')[0], 200)
        self.assertEqual(self.ask('/livery.js')[0], 200)
        self.assertEqual(self.ask('/livery.css')[0], 200)
        self.assertEqual(self.ask('/file/livery-source')[0], 403)
        self.assertEqual(self.ask('/file/livery-source?key=' + key)[0], 404)
        p = self.make()
        source = p.dir / p.doc['source']['file']
        source.write_bytes(b'glTF' + b'fixture')
        self.app.opened(p)
        self.assertEqual(self.ask('/file/livery-source?key=' + key), (200, source.read_bytes()))
        self.assertEqual(source.read_bytes(), b'glTFfixture')
        self.assertEqual(self.ask('/file/livery-source?key=' + key, Host='evil.example')[0], 403)
        with urllib.request.urlopen(self.url + '/livery.html') as r:
            self.assertIn("frame-ancestors 'self'", r.headers['Content-Security-Policy'])
            self.assertIn("'wasm-unsafe-eval'", r.headers['Content-Security-Policy'])
        with urllib.request.urlopen(self.url + '/') as r:
            self.assertIn("frame-ancestors 'none'", r.headers['Content-Security-Policy'])
            self.assertNotIn("'wasm-unsafe-eval'", r.headers['Content-Security-Policy'])

    def test_livery_source_rejects_invalid_large_and_external_files(self):
        key = self.app.key
        path = '/file/livery-source?key=' + key
        p = self.make()
        self.app.opened(p)
        source = p.dir / p.doc['source']['file']
        source.write_bytes(b'not a GLB')
        self.assertEqual(self.ask(path)[0], 400)
        with source.open('wb') as f:
            f.truncate(160 * 1024 * 1024 + 1)
        self.assertEqual(self.ask(path)[0], 413)
        source.unlink()
        fallback = p.dir / 'work/view.glb'
        fallback.parent.mkdir(exist_ok=True)
        fallback.write_bytes(b'glTFfallback')
        self.assertEqual(self.ask(path), (200, b'glTFfallback'))
        fallback.unlink()
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / 'outside.glb'
            target.write_bytes(b'glTFprivate')
            try:
                fallback.symlink_to(target)
            except (OSError, NotImplementedError):
                return  # platforms without symlink permission still test size/magic
            self.assertEqual(self.ask(path)[0], 404)

    def test_mistakes_get_words_not_a_crash(self):
        key = {'X-Key': self.app.key}
        for name, body in (('open', {'path': '/nowhere'}), ('change', {}), ('start', {'kind': 'x'}), ('new', {'title': '', 'source': ''}), ('donors', {'game': 'gt3r'})):
            code, text = self.ask('/api/' + name, body, **key)
            self.assertEqual(code, 400); self.assertTrue(json.loads(text)['error'])


if __name__ == '__main__':
    unittest.main()
