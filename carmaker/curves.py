"""The torque curve calculator: carkit's own sums (carkit/torquecurve.py), shown before anything is built."""
import sys

from . import jobs
from .project import ENGINE, ProjectError

sys.path.append(str(jobs.ROOT / 'carkit'))
import torquecurve as tc  # noqa: E402


def from_figures(e):
    """carkit's curve through the published peaks, with a gentler end: its law can reach nothing at all before the highest
    rpm. Real engines keep pulling, so past its peak the power falls no faster than the revs rise."""
    pts, notes = tc.make(e['power_ps'], e['power_rpm'], e['torque_nm'], e['torque_rpm'], e['redline_rpm'], tc.SHAPES[e.get('shape', 'na')])
    at = tc.nm_of_ps(e['power_ps'], e['power_rpm'])
    return [(r, max(t, at * (e['power_rpm'] / r) ** 2) if r > e['power_rpm'] else t) for r, t in pts], notes


def written(e):
    """The same as text for car.toml, or None when the figures do not fit together (carkit then says why)."""
    try:
        return tc.text(from_figures(e)[0])
    except (tc.CurveError, KeyError, ZeroDivisionError):
        return None


def look(doc, q):
    """q: {} for the present curve, {text, unit} for a measured one, {fresh: true} to make it from the figures,
    {scale_nm} to bring its peak to a figure. unit: nm, or ps, hp, kw for a power curve."""
    e, notes = doc.get('engine', {}), []
    redline = e.get('redline_rpm') or 0
    text = str(q.get('text') or ('' if q.get('fresh') else e.get('curve') or ''))
    try:
        if text.strip():
            pts = tc.parse(text)
            if any(r <= 0 or t < 0 for r, t in pts):
                raise tc.CurveError('Revs and torque must be above 0.')
            if q.get('unit') in tc.TO_HP:
                pts = tc.from_power(pts, q['unit'])
        else:
            if not all(e.get(k) for k in ENGINE):
                raise tc.CurveError("Fill in the engine's five figures first, or type a measured curve in here.")
            pts, notes = from_figures(e)
        if len({r for r, _ in pts}) < len(pts):
            raise tc.CurveError('Two points have the same revs.')
        if q.get('scale_nm'):
            pts = tc.scale(pts, float(q['scale_nm']))
        s = tc.stats(pts)
    except (tc.CurveError, ZeroDivisionError) as x:
        raise ProjectError(str(x)) from x
    wrong = list(dict.fromkeys(x for g in tc.LIMITS for x in tc.problems(pts, redline or pts[-1][0], g)))
    gears, d, t = [], doc.get('drivetrain', {}), doc.get('tires', {})
    size, speed = t.get('front' if d.get('drive') == 'FF' else 'rear') or t.get('front'), doc.get('reference', {}).get('top_speed_kmh')
    if redline and d.get('gears') and d.get('final_drive') and size:
        try:
            rows = tc.gear_table(pts, [float(x) for x in str(d['gears']).split()], d['final_drive'], tc.tyre_radius(size), redline, speed or 1)
            gears = [dict(ratio=g, top=round(v), rpm=round(rpm) if speed and ps else None, ps=round(ps) if speed and ps else None) for g, v, rpm, ps in rows]
        except (ValueError, AttributeError, ZeroDivisionError):
            notes = [*notes, 'The gears or the tyre size cannot be read, so there is no gear table.']
    return dict(text=tc.text(pts), points=[[r, round(n, 1), round(tc.ps_of_nm(n, r), 1)] for r, n in pts], redline=redline, notes=notes, problems=wrong,
                gears=gears, speed=speed, power=[round(s['ps']), round(s['hp']), round(s['power_rpm'])], torque=[round(s['nm']), round(s['torque_rpm'])])
