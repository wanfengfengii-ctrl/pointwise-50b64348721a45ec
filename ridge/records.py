from __future__ import annotations

from dataclasses import dataclass

SPACES = ('cal', 'sample')
MAX_VALUE_BYTES = 16 * 1024 * 1024
MAX_KEY_BYTES = 65535
MAX_SEQUENCE = (1 << 64) - 1


def check_space(space):
    if space not in SPACES:
        raise ValueError(f'unknown space: {space!r}')


@dataclass(frozen=True)
class Entry:
    seq: int
    space: str
    key: str
    value: bytes | None

    def __post_init__(self):
        check_space(self.space)
        if type(self.seq) is not int or not 0 < self.seq <= MAX_SEQUENCE:
            raise ValueError('invalid sequence')
        if not isinstance(self.key, str) or not 0 < len(self.key.encode('utf-8')) <= MAX_KEY_BYTES:
            raise ValueError('invalid key')
        if self.value is not None:
            if not isinstance(self.value, bytes) or len(self.value) > MAX_VALUE_BYTES:
                raise ValueError('invalid value')
