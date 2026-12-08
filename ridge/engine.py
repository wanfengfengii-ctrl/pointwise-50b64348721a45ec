from threading import Lock

from .journal import Journal
from .layout import Layout
from .records import Entry, SPACES, check_space
from .replay import restore
from .snapshot import Snapshot
from .tables import Tables


class Store:
    def __init__(self, directory, *, observer=None, meter=None, append_filter=None):
        layout = Layout(directory, meter, append_filter)
        self.tables = Tables(layout)
        self.journal = Journal(layout.recovery)
        self.pending, self.sequence = restore(self.tables, self.journal)
        # Journals whose rows are all covered by the published tables can be
        # dropped now that recovery has finished.
        self.journal.reconcile(self.tables.watermarks)
        layout.sync()
        self.observer = observer
        self.state = Lock()
        self.builders = {space: Lock() for space in SPACES}
        self.write_fault = False

    def put(self, space, key, value):
        if not isinstance(value, bytes):
            raise ValueError('put requires bytes')
        return self._write(space, key, value)

    def delete(self, space, key):
        return self._write(space, key, None)

    def _write(self, space, key, value):
        with self.state:
            if self.write_fault:
                raise OSError('reopen after failed append')
            row = Entry(self.sequence + 1, space, key, value)
            try:
                self.journal.append(row)
            except OSError:
                self.write_fault = True
                raise
            self.pending[space].apply(row)
            self.sequence = row.seq
            return row.seq

    def snapshot(self, space):
        check_space(space)
        with self.state:
            views = self.tables.views(space) + (self.pending[space].freeze(),)
        return Snapshot(views)

    def scan(self, space, start=None, stop=None):
        with self.snapshot(space) as snapshot:
            return snapshot.scan(start, stop)

    def _observe(self, phase, space):
        if self.observer is not None:
            self.observer(phase, space)

    def flush(self, space):
        check_space(space)
        with self.builders[space]:
            with self.state:
                frozen = self.pending[space].freeze()
                published = self.tables.runs(space)
                sequence = self.sequence
            if not frozen:
                return False
            # Seal the space journal before publishing so a crash between the
            # two steps leaves every acknowledged row discoverable.
            self.journal.rotate(space)
            staged = self.tables.prepare_flush(published, frozen)
            self._observe('before_publish', space)
            with self.state:
                self.tables.publish(space, staged, sequence, sequence)
                self.pending[space].retire(frozen)
                self._observe('after_publish', space)
                self.journal.checkpoint(space, self.tables.watermarks[space])
            return True

    def compact(self, space):
        check_space(space)
        with self.builders[space]:
            with self.state:
                published = self.tables.runs(space)
                tip = self.tables.tip
                watermark = self.tables.watermarks[space]
            if not published:
                return False
            staged = self.tables.prepare_compaction(published)
            self._observe('before_publish', space)
            with self.state:
                # Compaction folds only already published rows, so the
                # published watermark for this space must not advance.
                self.tables.publish(space, staged, tip, watermark)
                self._observe('after_publish', space)
            return True
