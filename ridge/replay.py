from .memtable import Memtable
from .merge import latest
from .records import SPACES


def restore(tables, journal):
    pending = {space: Memtable() for space in SPACES}
    persisted = {
        space: {row.key: row.seq for row in latest(tables.views(space))}
        for space in SPACES
    }
    sequence = tables.tip
    for row in journal.recover():
        sequence = max(sequence, row.seq)
        if row.seq > persisted[row.space].get(row.key, 0):
            pending[row.space].apply(row)
    return pending, sequence
