from dataclasses import dataclass

from .levels import LevelPolicy
from .manifest import Catalog
from .records import SPACES
from .run_repository import RunRepository


@dataclass(frozen=True)
class Prepared:
    runs: tuple


class Tables:
    def __init__(self, layout):
        self.catalog = Catalog(layout.catalog)
        self.repository = RunRepository(layout.tables)
        self.levels = LevelPolicy()
        roots = self.catalog.state.roots
        self.loaded = {space: self.repository.load(space, roots[space]) for space in SPACES}
        self.repository.sweep({name for group in roots.values() for name in group})

    @property
    def tip(self):
        return self.catalog.state.tip

    @property
    def watermarks(self):
        return dict(self.catalog.state.watermarks)

    def runs(self, space):
        return self.loaded[space]

    def views(self, space):
        return tuple(run.rows for run in self.loaded[space])

    def prepare_flush(self, published, pending):
        keep, rows = self.levels.flush(published, pending)
        return self._stage(keep, rows)

    def prepare_compaction(self, published):
        keep, rows = self.levels.compact(published)
        return self._stage(keep, rows)

    def _stage(self, keep, rows):
        new_run = self.repository.stage(rows)
        if new_run is not None:
            keep += (new_run,)
        return Prepared(keep)

    def publish(self, space, staged, sequence, watermark):
        old = self.loaded[space]
        names = tuple(run.name for run in staged.runs)
        manifest = self.catalog.publish(space, names, sequence, watermark)
        self.loaded[space] = staged.runs
        self.repository.remove(run.name for run in old if run.name not in names)
        return manifest.tip
