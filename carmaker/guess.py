"""First guesses from names and shapes: which parts are wheels, which material is what, where the nose points.

Everything here is a plain rule. The user sees each guess on the model and corrects it with a click."""
import os
import re

# what the user can choose for a material -> the stem of its new name. carkit and the games read the role from the name,
# so a stem must hold the words of its own role and of no other
ROLES = {
    'paint': 'paint_body',
    'livery': 'trim_livery',
    'glass': 'window_glass',
    'chrome': 'metal_shiny',
    'head': 'head_lamp',
    'tail': 'tail_lamp',
    'drl': 'drl_light',
    'plain': 'trim_part',
}
PARTS = ('body', 'tyre', 'rim', 'wheel', 'delete')

_W = r'(?:^|[^a-z])'      # a word's start: "rim" must not be found in "trim", nor "disc" in "discovery"
_E = r'(?=$|[^a-z])'
_TYRE = re.compile(rf'tyre|tire(?!d)|pneu|reifen|{_W}rubber{_E}|goodyear|michelin|pirelli|bridgestone', re.I)
_RIM = re.compile(rf'{_W}rims?{_E}|{_W}wheels?{_E}|alloy|felge|jante|spoke|{_W}cerchi', re.I)
_BRAKE = re.compile(rf'{_W}(?:brakes?|breaks?){_W}?(?:dis[ck]s?|calipers?)?{_E}|caliper|rotor|{_W}dis[ck]s?{_E}|{_W}hubs?{_E}|lug_?nut', re.I)
_NOT_WHEEL = re.compile(r'steer|interior|cockpit|leather|seat|(?:^|[^a-z])int_|volant|spare|arch|fender|well|brake_?light|break_?light|brake_?lamp', re.I)
_DROP = re.compile(rf'shadow|icosphere|{_W}ground{_E}|{_W}floor_?plane|collider|collision|rim_?blur|_lod_?[b-z1-9]{_E}|broken|shattered|{_W}damage', re.I)

_MATERIAL = [   # first match wins
    ('drl', re.compile(rf'{_W}drl|daytime|running_?light|angel_?eye|halo', re.I)),
    ('tail', re.compile(r'(?<!de)(?<!re)tail|rear_?(?:light|lamp)|(?:brake|break|stop)_?(?:light|lamp)|red_?(?:glass|lens|light|lamp)|(?:light|lamp)s?_?red', re.I)),
    ('glass', re.compile(r'(?:head|front)_?(?:light|lamp)s?_?(?:glass|cover|lens)|(?:glass|cover)_?(?:head|front)_?(?:light|lamp)|light_?glass|glass_?light', re.I)),
    ('head', re.compile(rf'head_?(?:light|lamp)|front_?(?:light|lamp)|{_W}(?:light|lamp)s?{_E}|light_?r{_E}|fog|xenon|{_W}bulb|emissi', re.I)),
    ('glass', re.compile(rf'glass|window|windscreen|windshield|{_W}vidro|{_W}vitre|scheibe', re.I)),
    ('chrome', re.compile(rf'chrome|mirror|{_W}metal{_E}|alumin|steel|exhaust|silver|{_W}rims?{_E}|{_W}alloy', re.I)),
    ('livery', re.compile(r'livery|decal|sponsor|sticker|badge|emblem|logo|plate', re.I)),
    ('paint', re.compile(rf'paint|carros|(?<![bs])lack{_E}|{_W}body(?:work|color|colour|shell)?{_E}|{_W}ext(?:erior)?{_E}', re.I)),
]


def material_role(name, info=None):
    """The most likely role of a source material, from its name (and from its transparency when the name says nothing)."""
    bare = re.sub(r'(?<=[a-z])(?=[A-Z])', '_', name)     # carPaint -> car_Paint
    if re.search(r'interior|cockpit|leather|carpet|seat|dash|(?:gauge|speedo|tacho)(?!.*glass)', bare, re.I):
        return 'plain'
    if re.search(rf'metal_?paint|paint_?metal|metallic_?paint', bare, re.I):
        return 'paint'
    for role, rx in _MATERIAL:
        if rx.search(bare):
            trim = role == 'paint' and re.search(r'detail|plastic', bare, re.I) and not re.search(r'paint', bare, re.I)
            return 'plain' if trim else role     # "Ext_Details" is what sits on the paint
    alpha = (info or {}).get('alpha')
    return 'glass' if alpha is not None and alpha < 0.95 else 'plain'


def material_roles(materials):
    """{name: role} for all of a model's materials. A beginning they all share ("Vehicle_Exterior_mm_") says nothing."""
    names = list(materials)
    shared = os.path.commonprefix(names) if len(names) > 2 else ''
    shared = shared[:max((shared.rfind(c) for c in '_ .:|/-'), default=-1) + 1]
    return {n: material_role(n[len(shared):] or n, materials[n]) for n in names}


def _size(o):
    return [o['hi'][i] - o['lo'][i] for i in range(3)]


def _centre(o):
    return [(o['hi'][i] + o['lo'][i]) / 2 for i in range(3)]


def _round_side_on(o, tolerance):
    x, y, z = _size(o)
    return z > 0 and y > 0 and abs(y - z) / max(y, z) < tolerance


def _bounds(objects):
    return ([min(o['lo'][i] for o in objects) for i in range(3)], [max(o['hi'][i] for o in objects) for i in range(3)])


def _swap(o):
    """The part with x and y exchanged, for a car that lies along x: the rules below are written for one along y."""
    return dict(o, lo=[o['lo'][1], o['lo'][0], o['lo'][2]], hi=[o['hi'][1], o['hi'][0], o['hi'][2]])


def part_roles(objects):
    """{object name: part} for a model whose up axis is z."""
    if not objects:
        return {}
    # a part of several materials is no wheel because one of them is named "tyre"
    text = {o['name']: re.sub(r'(?<=[a-z])(?=[A-Z])', '_', o['name'] + ' ' + (o['mats'][0] if len(o['mats']) == 1 else '')) for o in objects}
    roles = {n: 'delete' if _DROP.search(t) else 'body' for n, t in text.items()}
    car = [o for o in objects if roles[o['name']] != 'delete'] or objects     # a stray ball or floor must not set the car's size
    lo, hi = _bounds(car)
    if hi[0] - lo[0] > hi[1] - lo[1]:
        car = [_swap(o) for o in car]
        lo, hi = _bounds(car)
    objects = car
    length, height = hi[1] - lo[1], hi[2] - lo[2]
    for o in objects:
        t = text[o['name']]
        if o['lo'][2] > lo[2] + height * 0.35 or _size(o)[2] > 0.26 * length or _NOT_WHEEL.search(t):
            continue        # too high up, or too tall for a wheel (one part may hold all four)
        if _TYRE.search(t):
            if _size(o)[2] > 0.08 * length:
                roles[o['name']] = 'tyre'
        elif _BRAKE.search(t):
            roles[o['name']] = 'wheel'
        elif _RIM.search(t):
            roles[o['name']] = 'rim'
    # door and window rubbers: a real tyre reaches as low as the lowest one
    named = [o for o in objects if roles[o['name']] == 'tyre']
    if named:
        ground = min(o['lo'][2] for o in named)
        for o in named:
            if o['lo'][2] > ground + 0.12 * _size(o)[2]:
                roles[o['name']] = 'body'

    if 'tyre' not in roles.values():
        # no name helps: a tyre is round seen from the side, stands on the ground and is the biggest such part at its hub
        near = [o for o in objects if roles[o['name']] != 'delete' and _round_side_on(o, 0.08)
                and 0.09 * length < _size(o)[2] < 0.24 * length and _size(o)[1] < 0.24 * length
                and o['lo'][2] < lo[2] + 0.06 * height]
        for o in near:
            c = _centre(o)
            rivals = [p for p in near if abs(_centre(p)[1] - c[1]) < 0.05 * length and abs(_centre(p)[0] - c[0]) < 0.1 * length]
            if _size(o)[2] >= max(_size(p)[2] for p in rivals) * 0.999:
                roles[o['name']] = 'tyre'

    # everything that lies inside a single tyre belongs to that wheel
    tyres = [o for o in objects if roles[o['name']] == 'tyre' and _round_side_on(o, 0.15)]
    for o in objects:
        if roles[o['name']] in ('tyre', 'delete', 'rim'):
            continue
        for t in tyres:
            slack = 0.04 * _size(t)[2]
            if all(o['lo'][i] >= t['lo'][i] - slack and o['hi'][i] <= t['hi'][i] + slack for i in (1, 2)) and \
                    abs(_centre(o)[0] - _centre(t)[0]) < _size(t)[2] * 0.5:
                # a rim fills most of the tyre's height and has its width too; a brake disc is thin or small
                big = _size(o)[2] > 0.62 * _size(t)[2] and _size(o)[0] > 0.45 * _size(t)[0]
                roles[o['name']] = 'rim' if big else 'wheel'
                break
    return roles


def front(objects, materials_roles):
    """Where the nose points ('+y', '-y', '+x', '-x') and whether the lamps' names say so, or it is only a guess."""
    lo, hi = _bounds(objects)
    axis = 1 if hi[1] - lo[1] >= hi[0] - lo[0] else 0
    mid = (lo[axis] + hi[axis]) / 2
    score, weight = 0.0, 0
    for o in objects:
        c = _centre(o)[axis] - mid
        text = o['name'] + ' ' + ' '.join(o['mats'])
        half = (hi[axis] - lo[axis]) / 2 or 1
        if _size(o)[axis] > half:       # a part along the whole car says nothing about either end
            continue
        # "lights" alone may be at either end: only a name that says head or front counts
        kinds = {materials_roles.get(m) if materials_roles.get(m) != 'head' or re.search(r'head|front', m, re.I) else None for m in o['mats']}
        if re.search(r'head_?(light|lamp)|bonnet|hood|front_?bumper', text, re.I) or kinds == {'head'}:
            score += c / half; weight += 1
        elif re.search(r'tail_?(light|lamp)|trunk|boot|rear_?bumper|exhaust|spoiler', text, re.I) or kinds == {'tail'}:
            score -= c / half; weight += 1
    sure = weight > 0 and abs(score) / weight > 0.35
    return ('+' if score > 0 else '-') + 'xy'[axis], sure
