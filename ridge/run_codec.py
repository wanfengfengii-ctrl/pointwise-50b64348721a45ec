from .frame import CorruptFile
from .record_codec import decode, encode

MAGIC = b'VIBRUN1\n'


def pack(rows):
    return MAGIC + b''.join(encode(row) for row in rows)


def unpack(raw, space):
    if not raw.startswith(MAGIC):
        raise CorruptFile('invalid table signature')
    rows, _ = decode(raw[len(MAGIC):])
    if not rows or any(row.space != space for row in rows):
        raise CorruptFile('invalid table partition')
    if any(left.key >= right.key for left, right in zip(rows, rows[1:])):
        raise CorruptFile('unordered table')
    return rows
