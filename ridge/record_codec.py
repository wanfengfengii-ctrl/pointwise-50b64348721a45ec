import struct

from .frame import CorruptFile, pack_frame, unpack_frames
from .records import Entry, MAX_KEY_BYTES, MAX_VALUE_BYTES, SPACES

FIELDS = struct.Struct('<QBHi')
MAX_BODY = FIELDS.size + MAX_KEY_BYTES + MAX_VALUE_BYTES


def encode(entry):
    key = entry.key.encode('utf-8')
    length = -1 if entry.value is None else len(entry.value)
    body = FIELDS.pack(entry.seq, SPACES.index(entry.space), len(key), length)
    return pack_frame(body + key + (entry.value or b''))


def decode_body(body):
    seq, partition, key_size, value_size = FIELDS.unpack_from(body)
    key_end = FIELDS.size + key_size
    if partition >= len(SPACES) or value_size < -1 or key_end + max(value_size, 0) != len(body):
        raise CorruptFile('invalid record fields')
    try:
        key = body[FIELDS.size:key_end].decode('utf-8')
        value = None if value_size == -1 else body[key_end:]
        return Entry(seq, SPACES[partition], key, value)
    except ValueError as exc:
        raise CorruptFile('invalid record') from exc


def decode(raw, *, allow_tail=False):
    frames, valid = unpack_frames(raw, FIELDS.size + 1, MAX_BODY, allow_tail=allow_tail)
    return tuple(decode_body(body) for body in frames), valid
