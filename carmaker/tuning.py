"""The parts a car comes with and can buy, and its suspension: GT4 R-Spec's [parts] and [raw.SUSPENSION] sections."""
import re

from .project import ProjectError

# (group, name, [(the game's name, what it is called)]): of each group one part at a time is on the car
PARTS = [
    ('nat', 'NA tuning', [('nat_1', 'Stage 1'), ('nat_2', 'Stage 2'), ('nat_3', 'Stage 3')]),
    ('tbk', 'Turbo kit', [('tbk_1', 'Stage 1'), ('tbk_2', 'Stage 2'), ('tbk_3', 'Stage 3'), ('tbk_4', 'Stage 4'), ('tbk_5', 'Stage 5')]),
    ('spc', 'Supercharger', [('spc_on', 'Supercharger')]),
    ('icl', 'Intercooler', [('icl_sports', 'Sports'), ('icl_racing_big', 'Racing')]),
    ('nos', 'Nitrous', [('nos_on', 'Nitrous')]),
    ('ptp', 'Port polish', [('ptp_on', 'Port polish')]),
    ('egb', 'Engine balancing', [('egb_on', 'Engine balancing')]),
    ('dsp', 'Displacement up', [('dsp_on', 'Displacement up')]),
    ('cpu', 'Computer', [('cpu_on', 'Sports computer')]),
    ('muf', 'Exhaust', [('muf_sports', 'Sports'), ('muf_semi_racing', 'Semi-racing'), ('muf_racing', 'Racing')]),
    ('tms', 'Gearbox', [('tms_close', 'Close'), ('tms_super_close', 'Super close'), ('tms_variable', 'Fully adjustable')]),
    ('clt', 'Clutch', [('clt_high', 'Sports'), ('clt_twin', 'Twin plate'), ('clt_triple', 'Triple plate')]),
    ('fly', 'Flywheel', [('fly_light', 'Sports'), ('fly_cr_mo', 'Semi-racing'), ('fly_light_cr_mo', 'Racing')]),
    ('prp', 'Propeller shaft', [('prp_on', 'Carbon shaft')]),
    ('lsd', 'Limited slip', [('lsd_1', '1-way'), ('lsd_15', '1.5-way'), ('lsd_2', '2-way'), ('lsd_variable', 'Fully adjustable'), ('lsd_ayc', 'Yaw control')]),
    ('vcd', 'Centre differential', [('vcd_on', 'Adjustable')]),
    ('sus', 'Suspension', [('sus_sports', 'Sports'), ('sus_semi_racing', 'Semi-racing'), ('sus_racing', 'Racing'), ('sus_original', 'Original (tuners)')]),
    ('bkt', 'Brakes', [('bkt_racing', 'Racing')]),
    ('bbl', 'Brake balance', [('bbl_on', 'Brake balance controller')]),
    ('tir', 'Tires', [('tir_n1', 'Comfort N1'), ('tir_n2', 'Comfort N2'), ('tir_n3', 'Comfort N3'), ('tir_s1', 'Sports S1'), ('tir_s2', 'Sports S2'), ('tir_s3', 'Sports S3'),
                      ('tir_r1', 'Racing R1'), ('tir_r2', 'Racing R2'), ('tir_r3', 'Racing R3'), ('tir_r4', 'Racing R4'), ('tir_r5', 'Racing R5'), ('tir_dirt', 'Dirt'), ('tir_snow', 'Snow')]),
    ('wtr', 'Weight reduction', [('wtr_1', 'Stage 1'), ('wtr_2', 'Stage 2'), ('wtr_3', 'Stage 3')]),
    ('rig', 'Body stiffness', [('rig_on', 'Stiffer body')]),
    ('sms', 'Stability control', [('sms_on', 'Stability control')]),
    ('tcs', 'Traction control', [('tcs_on', 'Traction control')])]
NAMES = [n for _, _, rows in PARTS for n, _ in rows]
# GT3 Revisited's names for the same tires, which GT4 reads too
ALIAS = {'tir_sports': 'tir_s2', 'tir_super_hard': 'tir_r1', 'tir_hard': 'tir_r2', 'tir_medium_hard': 'tir_r2', 'tir_medium': 'tir_r3', 'tir_medium_soft': 'tir_r3',
         'tir_soft': 'tir_r4', 'tir_super_soft': 'tir_r5'}
STOCKS = [f'{g}_stock' for g, _, _ in PARTS if g != 'tir']


def _names(text, stock=False):
    out = []
    for w in re.split(r'[,\s]+', str(text or '').lower()):
        w = ALIAS.get(w, w)
        if w.endswith('*'):
            start = w[:-1]
            out += [n for n in NAMES if n.startswith(start) and (re.fullmatch(r'[a-z]+_', start) or n[len(start):].isdigit())]
        elif w in NAMES or stock and w in STOCKS:
            out.append(w)
    return list(dict.fromkeys(out))


def read_parts(parts, prices):
    """The two sections as the app shows them. shop: donor (as the donor), plus (the donor's and these) or only (these alone)."""
    words = re.split(r'[,\s]+', str(parts.get('shop', '')).lower())
    return dict(stock=_names(parts.get('stock'), True), shop='donor' if 'shop' not in parts else 'plus' if 'all' in words else 'only', sold=_names(parts.get('shop')),
                never=_names(parts.get('not_sold')), donor=str(parts.get('donor') or ''), prices={k: v for k, v in prices.items() if k in NAMES})


def write_parts(q):
    """({key: value} for [parts], {part: price} for [parts.prices])."""
    stock = [n for n in dict.fromkeys(q.get('stock') or []) if n in NAMES or n in STOCKS]
    group = [n.split('_')[0] for n in stock]
    if len(set(group)) < len(group):
        raise ProjectError('Only one part of each kind can be on the car.')
    sold, never = ([n for n in NAMES if n in (q.get(k) or [])] for k in ('sold', 'never'))
    out, mode = {}, q.get('shop')
    if stock:
        out['stock'] = ', '.join(stock)
    if mode == 'only':
        out['shop'] = ', '.join(sold) or 'none'
    elif mode == 'plus' and sold:
        out['shop'] = ', '.join(['all', *sold])
    if never and mode != 'only':
        out['not_sold'] = ', '.join(never)
    donor = str(q.get('donor') or '').strip().lower()
    if donor:
        if not re.fullmatch(r'[a-z0-9_]{1,64}', donor):
            raise ProjectError('The car that lends parts is named by its label on the disc, such as supra_rz_97.')
        out['donor'] = donor
    prices = {}
    for k, v in (q.get('prices') or {}).items():
        if k not in NAMES or v in ('', None):
            continue
        if k == 'rig_on':
            raise ProjectError('The game cannot give body stiffness a price of its own.')
        most = 99999999 if k[:3] in ('nat', 'tbk') else 65535
        if not 0 <= float(v) <= most:
            raise ProjectError(f'The price of {k} must lie between 0 and {most}.')
        prices[k] = int(float(v))
    return out, prices


# What the game keeps in a suspension's record: key: (least, most, as sold, factor, added, wide, lowest and highest value)
SPRINGS = {'spring_f': (0x34, 0x35, 0x36, 10, 0, False, 0.1, 25.5), 'spring_r': (0x37, 0x38, 0x39, 10, 0, False, 0.1, 25.5),
           'ride_f': (0x00, 0x02, 0x04, 1, 0, True, 10, 400), 'ride_r': (0x06, 0x08, 0x0A, 1, 0, True, 10, 400),
           'camber_f': (0x0F, 0x10, 0x11, 10, 0, False, 0, 12), 'camber_r': (0x12, 0x13, 0x14, 10, 0, False, 0, 12),
           'toe_f': (0x27, 0x28, 0x29, 1, 128, False, -100, 100), 'toe_r': (0x2A, 0x2B, 0x2C, 1, 128, False, -100, 100)}
# levels: key: [(steps, softest, stiffest, the level as sold)], alike for both stages of a damper
LEVELS = {'bar_f': [(0x66, 0x67, 0x68, 0x69)], 'bar_r': [(0x6A, 0x6B, 0x6C, 0x6D)],
          'bound_f': [(0x48, 0x49, 0x4A, 0x4B), (0x48, 0x4C, 0x4D, 0x4E)], 'rebound_f': [(0x4F, 0x50, 0x51, 0x52), (0x4F, 0x53, 0x54, 0x55)],
          'bound_r': [(0x56, 0x57, 0x58, 0x59), (0x56, 0x5A, 0x5B, 0x5C)], 'rebound_r': [(0x5D, 0x5E, 0x5F, 0x60), (0x5D, 0x61, 0x62, 0x63)]}
SAID = dict(spring='Spring rate', ride='Ride height', camber='Camber', toe='Toe', bar='Anti-roll bar', bound='Damper, bound', rebound='Damper, rebound')
OURS = {o for v in SPRINGS.values() for o in v[:3]} | {o for v in LEVELS.values() for r in v for o in r}


def _offset(key):
    try:
        return int(key.split(':')[0], 0)
    except ValueError:
        return None


def _number(v):
    try:
        return float(int(v, 0) if str(v).lower().startswith('0x') else v)
    except (TypeError, ValueError):
        return None


def read_suspension(stock, every):
    """Two [raw.SUSPENSION] sections, for the part as sold and for every one, as {all, key: {...}}."""
    out = {'all': bool(every) and not stock}
    b = {_offset(k): _number(v) for k, v in {**every, **stock}.items()}
    for k, (lo, hi, at, times, plus, *_ ) in SPRINGS.items():
        got = {n: None if b.get(o) is None else round((b[o] - plus) / times, 2) for n, o in (('least', lo), ('most', hi), ('value', at))}
        if got['least'] == got['most'] == got['value']:
            got['least'] = got['most'] = None
        if any(v is not None for v in got.values()):
            out[k] = got
    for k, rows in LEVELS.items():
        got = {n: b.get(o) for n, o in zip(('steps', 'least', 'most', 'value'), rows[0])}
        if any(v is not None for v in got.values()):
            out[k] = got
    return out


def write_suspension(q):
    """{'0x36': 80, ...} from what the app shows."""
    out, every = {}, bool(q.get('all'))

    def given(row, name, n):
        v = row.get(n)
        if v in ('', None):
            return None
        v = _number(v)
        if v is None:
            raise ProjectError(f'{name}: that is not a number.')
        return v
    for k in (*SPRINGS, *LEVELS):
        row = q.get(k) or {}
        end = {'f': 'front', 'r': 'rear'}[k[-1]]
        name = f'{SAID[k[:-2]]}, {end}'
        got = {n: given(row, name, n) for n in ('least', 'most', 'value', 'steps')}
        if all(v is None for v in got.values()):
            continue
        if k in SPRINGS:
            lo, hi, at, times, plus, wide, low, high = SPRINGS[k]
            if got['value'] is None or (got['least'] is None) != (got['most'] is None):
                raise ProjectError(f'{name}: give the value the car is sold with, and for a range both its ends.')
            if got['least'] is None:
                if every:
                    raise ProjectError(f'{name}: for every suspension give the least and the most too, or it could no longer be adjusted.')
                got['least'] = got['most'] = got['value']
            if not low <= got['least'] <= got['value'] <= got['most'] <= high:
                raise ProjectError(f'{name}: the values must lie between {low:g} and {high:g}, the sold one between the least and the most.')
            for o, n in ((lo, 'least'), (hi, 'most'), (at, 'value')):
                out[f'0x{o:02X}' + (':u16' if wide else '')] = round(got[n] * times + plus)
        else:
            if None in got.values():
                raise ProjectError(f'{name}: fill in all four fields, or none.')
            steps, level, soft, stiff = (int(got[n]) for n in ('steps', 'value', 'least', 'most'))
            if not 1 <= level <= steps <= 20 or not 0 <= soft <= stiff <= 255:
                raise ProjectError(f'{name}: at most 20 levels with the sold one among them, and a stiffness from 0 to 255.')
            for row_ in LEVELS[k]:
                out.update({f'0x{o:02X}': v for o, v in zip(row_, (steps, soft, stiff, level))})
    return out


def others(section):
    """The bytes of a [raw.SUSPENSION] section that the app does not show: they stay."""
    return {k: v for k, v in section.items() if _offset(k) not in OURS}


def tyre(text):
    """A tire size as the games read it, or a word of what is wrong."""
    m = re.fullmatch(r'\s*(\d{3})\s*/\s*(\d{1,3})\s*Z?R\s*(\d\d(?:\.\d)?)\s*', str(text), re.I)
    if not m or int(m[1]) % 5 or int(m[2]) % 5 or not 100 <= int(m[1]) <= 500 or not 5 <= int(m[2]) <= 100 or not 10 <= float(m[3]) <= 25.5:
        raise ProjectError('Write a tire size like 225/40R18. Width and aspect go in steps of 5.')
    return f'{m[1]}/{int(m[2])}R{float(m[3]):g}'


def view(get):
    """get(section) -> dict. For the page."""
    return dict(parts=read_parts(get('parts'), get('parts.prices')), suspension=read_suspension(get('raw.SUSPENSION'), get('raw.SUSPENSION.all')),
                list=[dict(key=g, name=n, items=[dict(key=k, name=t) for k, t in rows]) for g, n, rows in PARTS])


def sections(q, get):
    """{section: {key: value}} that the page's changes make; an empty one is to go."""
    out = {}
    if 'parts' in q:
        out['parts'], out['parts.prices'] = write_parts(q['parts'])
    if 'suspension' in q:
        new, every = write_suspension(q['suspension']), bool(q['suspension'].get('all'))
        for name, mine in (('raw.SUSPENSION', not every), ('raw.SUSPENSION.all', every)):
            out[name] = {**others(get(name)), **(new if mine else {})}
    return out
