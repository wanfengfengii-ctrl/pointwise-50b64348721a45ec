import json
import re
from dataclasses import dataclass

from .frame import CorruptFile
from .records import MAX_SEQUENCE, SPACES

RUN_NAME = re.compile(r'r-[0-9a-f]{32}\.sst\Z')


@dataclass(frozen=True)
class Manifest:
    tip: int
    roots: dict

    @classmethod
    def empty(cls):
        return cls(0, {space: () for space in SPACES})


def encode(manifest):
    data = {'version': 1, 'tip': manifest.tip, 'runs': manifest.roots}
    return json.dumps(data, sort_keys=True, separators=(',', ':')).encode('ascii') + b'\n'


def decode(raw):
    try:
        data = json.loads(raw)
        tip, roots = data['tip'], data['runs']
        if data['version'] != 1 or type(tip) is not int or not 0 <= tip <= MAX_SEQUENCE:
            raise ValueError('unsupported catalog')
        if not isinstance(roots, dict) or set(roots) != set(SPACES):
            raise ValueError('invalid spaces')
        names = set()
        for group in roots.values():
            if not isinstance(group, list):
                raise ValueError('invalid run list')
            for name in group:
                if not isinstance(name, str) or RUN_NAME.fullmatch(name) is None or name in names:
                    raise ValueError('invalid run name')
                names.add(name)
        return Manifest(tip, {space: tuple(roots[space]) for space in SPACES})
    except (KeyError, TypeError, ValueError) as exc:
        raise CorruptFile('invalid catalog') from exc
