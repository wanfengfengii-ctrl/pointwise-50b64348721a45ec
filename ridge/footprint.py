import os
import stat
from contextlib import contextmanager
from pathlib import Path
from threading import RLock


class Footprint:
    def __init__(self, root):
        self.root = Path(root)
        self.peak = 0
        self._open = set()
        self._lock = RLock()

    @contextmanager
    def track(self, fd):
        with self._lock:
            self._open.add(fd)
        try:
            yield
        finally:
            with self._lock:
                self._open.remove(fd)

    def sample(self):
        with self._lock:
            lengths = {}
            for path in self.root.rglob('*'):
                try:
                    info = path.stat()
                except FileNotFoundError:
                    continue
                if stat.S_ISREG(info.st_mode):
                    lengths[info.st_dev, info.st_ino] = info.st_size
            for fd in self._open:
                info = os.fstat(fd)
                lengths[info.st_dev, info.st_ino] = info.st_size
            total = sum(lengths.values())
            self.peak = max(self.peak, total)
            return total
