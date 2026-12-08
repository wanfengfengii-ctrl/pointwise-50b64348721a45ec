import struct
import zlib

HEADER = struct.Struct('<II')


class CorruptFile(ValueError):
    pass


def pack_frame(body):
    return HEADER.pack(len(body), zlib.crc32(body)) + body


def unpack_frames(raw, min_size, max_size, *, allow_tail=False):
    frames = []
    pos = 0
    while pos < len(raw):
        if len(raw) - pos < HEADER.size:
            if allow_tail:
                break
            raise CorruptFile('truncated frame header')
        length, checksum = HEADER.unpack_from(raw, pos)
        if not min_size <= length <= max_size:
            raise CorruptFile('invalid frame length')
        start = pos + HEADER.size
        end = start + length
        if end > len(raw):
            if allow_tail:
                break
            raise CorruptFile('truncated frame payload')
        body = raw[start:end]
        if zlib.crc32(body) != checksum:
            raise CorruptFile('frame checksum mismatch')
        frames.append(body)
        pos = end
    return frames, pos
