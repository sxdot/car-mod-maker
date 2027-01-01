"""The games' .ini files: read as the games do, and changed line by line, so everything else in a file stays as it was."""
import re

_HEAD = re.compile(r'\s*\[([^\]]*)\]\s*(?:[;#].*)?$')


def decode(data):
    try:
        return data.decode('utf-8-sig')
    except UnicodeDecodeError:
        return data.decode('cp1252', 'replace')


def value(text, hashes=True):
    """A value without its comment: that begins with ; or # after a space."""
    text = text.strip()
    m = re.search(r'(?<=[ \t])[;#]' if hashes else r'(?<=[ \t]);', text[1:])
    return text[:m.start() + 1].strip() if m else text


def lines(text):
    """(line, section, key or None) of every line."""
    at = ''
    for line in text.splitlines(keepends=True):
        bare, key = line.strip(), None
        if bare and bare[0] not in ';#':
            m = _HEAD.match(line)
            if m:
                at = m[1].strip().lower()
            elif '=' in bare:
                key = bare.split('=', 1)[0].strip()
        yield line, at, key


def read(data):
    """{section: {key: value}}: small letters, but for the names of paints. A section may come twice, and the last value counts."""
    out = {}
    for line, at, key in lines(decode(data)):
        if key is not None:
            out.setdefault(at, {})[key if at == 'paints' else key.lower()] = value(line.split('=', 1)[1], at != 'livery')
        elif _HEAD.match(line) and line.strip()[:1] == '[':
            out.setdefault(at, {})
    return out


def put(text, section, changes):
    """Set keys of a section, or take them out (None)."""
    want, sect = {k.lower(): v for k, v in changes.items()}, section.lower()
    rows = list(lines(text))
    end = '\r\n' if '\r\n' in text else '\n'
    last = {key.lower(): i for i, (_, at, key) in enumerate(rows) if at == sect and key is not None}
    out, spot = [], None
    for i, (line, at, key) in enumerate(rows):
        if at == sect and key is not None and key.lower() in want:
            new = want[key.lower()]
            if new is not None and last[key.lower()] == i:
                old = line.split('=', 1)[1]
                note = old.strip()[len(value(old)):].strip()
                out.append(f'{line.split("=", 1)[0].rstrip()} = {new}' + (f'   {note}' if note else '') + end)
                spot = len(out)
            continue
        out.append(line if line.endswith('\n') else line + end)
        if at == sect and line.strip():
            spot = len(out)
    new = [f'{k} = {v}{end}' for k, v in changes.items() if v is not None and k.lower() not in last]
    if new and spot is None:
        if out and out[-1].strip():
            out.append(end)
        out.append(f'[{section}]{end}'); spot = len(out)
    if new:
        out[spot:spot] = new
    return ''.join(out)


def whole(text, section, pairs):
    """Give a section exactly these [(key, value)], in this order; an empty list takes it out."""
    sect, rows = section.lower(), list(lines(text))
    end = '\r\n' if '\r\n' in text else '\n'
    first = next((i for i, (_, at, _k) in enumerate(rows) if at == sect), None)
    block = [f'[{section}]{end}', *(f'{k} = {v}{end}' for k, v in pairs), end] if pairs else []
    if first is None:
        return text + (end if text and not text.endswith('\n') else '') + (end if block else '') + ''.join(block)
    return ''.join([*(r[0] for r in rows[:first]), *block, *(r[0] if r[0].endswith('\n') else r[0] + end for r in rows[first:] if r[1] != sect)])
