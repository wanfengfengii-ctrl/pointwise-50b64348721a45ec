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
    # Highest sequence number already folded into the published runs of each
    # space. Rows from the journal at or below this watermark are covered by
    # the tables and may be discarded during recovery.
    watermarks: dict

    @classmethod
    def empty(cls):
        return cls(0, {space: () for space in SPACES},
                   {space: 0 for space in SPACES})


def encode(manifest):
    data = {
        'version': 2,
        'tip': manifest.tip,
        'runs': manifest.roots,
        'watermarks': manifest.watermarks,
    }
    return json.dumps(data, sort_keys=True, separators=(',', ':')).encode('ascii') + b'\n'


def _load_roots(data):
    roots = data['runs']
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
    return {space: tuple(roots[space]) for space in SPACES}


def decode(raw):
    try:
        data = json.loads(raw)
        version = data['version']
        tip = data['tip']
        if type(tip) is not int or not 0 <= tip <= MAX_SEQUENCE:
            raise ValueError('unsupported catalog')
        roots = _load_roots(data)
        watermarks = {space: 0 for space in SPACES}
        if version == 2:
            stored = data['watermarks']
            if not isinstance(stored, dict) or set(stored) != set(SPACES):
                raise ValueError('invalid watermarks')
            for space in SPACES:
                mark = stored[space]
                if type(mark) is not int or not 0 <= mark <= tip:
                    raise ValueError('invalid watermark')
                watermarks[space] = mark
        elif version != 1:
            raise ValueError('unsupported catalog')
        return Manifest(tip, roots, watermarks)
    except (KeyError, TypeError, ValueError) as exc:
        raise CorruptFile('invalid catalog') from exc
