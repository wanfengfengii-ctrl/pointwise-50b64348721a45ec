import os
from contextlib import contextmanager, nullcontext
from pathlib import Path


class ShortWrite(OSError):
    pass


class Volume:
    def __init__(self, path, meter=None, append_filter=None):
        self.path = Path(path)
        self.path.mkdir(parents=True, exist_ok=True)
        self.meter = meter
        self.append_filter = append_filter
        self.measure()

    def measure(self):
        if self.meter is not None:
            self.meter.sample()

    def sync_directory(self):
        fd = os.open(self.path, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    @contextmanager
    def open(self, name, mode):
        with (self.path / name).open(mode, buffering=0) as stream:
            tracking = nullcontext() if self.meter is None else self.meter.track(stream.fileno())
            with tracking:
                yield stream

    def read(self, name):
        with self.open(name, 'rb') as stream:
            return stream.read()

    def write(self, name, data, append=False):
        payload = self.append_filter(data) if append and self.append_filter is not None else data
        with self.open(name, 'ab' if append else 'wb') as stream:
            self.measure()
            remaining = memoryview(payload)
            while remaining:
                written = stream.write(remaining)
                if not written:
                    raise ShortWrite(f'no progress writing {name}')
                remaining = remaining[written:]
                self.measure()
            os.fsync(stream.fileno())
        self.sync_directory()
        if len(payload) != len(data):
            raise ShortWrite(f'partial append to {name}')

    def atomic_write(self, name, data):
        temporary = f'.{name}.new'
        self.write(temporary, data)
        self.move(temporary, name)

    def move(self, source, target):
        os.replace(self.path / source, self.path / target)
        self.measure()
        self.sync_directory()

    def remove(self, name):
        (self.path / name).unlink(missing_ok=True)
        self.measure()
        self.sync_directory()

    def truncate(self, name, length):
        with self.open(name, 'r+b') as stream:
            stream.truncate(length)
            self.measure()
            os.fsync(stream.fileno())
