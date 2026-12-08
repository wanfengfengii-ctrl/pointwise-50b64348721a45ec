from threading import Lock

from .merge import live
from .ranges import select, validate_bounds


class Snapshot:
    def __init__(self, views):
        self._views = tuple(views)
        self._lock = Lock()

    def scan(self, start=None, stop=None):
        validate_bounds(start, stop)
        with self._lock:
            views = self._views
        if views is None:
            raise ValueError('snapshot is closed')
        selected = (select(rows, start, stop) for rows in views)
        return [(row.key, row.value) for row in live(selected)]

    def close(self):
        with self._lock:
            self._views = None

    def __enter__(self):
        return self

    def __exit__(self, *unused):
        self.close()
