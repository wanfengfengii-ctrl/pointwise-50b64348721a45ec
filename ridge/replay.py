from .memtable import Memtable
from .merge import latest
from .records import SPACES


def restore(tables, journal):
    pending = {space: Memtable() for space in SPACES}
    watermarks = tables.watermarks
    persisted = {
        space: {row.key: row.seq for row in latest(tables.views(space))}
        for space in SPACES
    }
    sequence = tables.tip
    for row in journal.recover():
        sequence = max(sequence, row.seq)
        # The per-space watermark is a lower bound: a key missing from the
        # published runs may have been deleted, so its old journal rows must
        # not be resurrected by a per-key lookup alone.
        baseline = max(persisted[row.space].get(row.key, 0), watermarks[row.space])
        if row.seq > baseline:
            pending[row.space].apply(row)
    return pending, sequence
