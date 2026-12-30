"""A small TOML writer for car.toml (Python only reads TOML)."""
import json
import re


def _key(k):
    return k if re.fullmatch(r'[A-Za-z0-9_-]+', k) else json.dumps(k, ensure_ascii=False)


def _value(v):
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        # JSON's escapes are all valid in a TOML basic string; DEL is the one character JSON leaves bare
        return json.dumps(v, ensure_ascii=False).replace('\x7f', '\\u007F')
    if isinstance(v, (list, tuple)):
        return '[' + ', '.join(_value(x) for x in v) + ']'
    if isinstance(v, dict):
        return '{' + ', '.join(f'{_key(k)} = {_value(x)}' for k, x in v.items()) + '}'
    raise TypeError(f'cannot write {type(v).__name__} to TOML')


def _is_tables(v):
    return isinstance(v, list) and v and all(isinstance(x, dict) for x in v)


def _table(out, path, table, header):
    plain = {k: v for k, v in table.items() if v is not None and not isinstance(v, dict) and not _is_tables(v)}
    deep = {k: v for k, v in table.items() if isinstance(v, dict) or _is_tables(v)}
    if path and (plain or not deep or header.startswith('[[')):
        out.append(header)
    out += [f'{_key(k)} = {_value(v)}' for k, v in plain.items()]
    if plain or (path and header.startswith('[[')):
        out.append('')
    for k, v in deep.items():
        name = f'{path}.{_key(k)}' if path else _key(k)
        for item in (v if isinstance(v, list) else [v]):
            _table(out, name, item, f'[[{name}]]' if isinstance(v, list) else f'[{name}]')


def dumps(doc):
    out = []
    _table(out, '', doc, '')
    return '\n'.join(out).rstrip('\n') + '\n'
