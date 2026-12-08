from .merge import BY_KEY


class Memtable:
    def __init__(self):
        self._rows = {}

    def apply(self, row):
        previous = self._rows.get(row.key)
        if previous is None or previous.seq < row.seq:
            self._rows[row.key] = row

    def freeze(self):
        return tuple(sorted(self._rows.values(), key=BY_KEY))

    def retire(self, frozen):
        for row in frozen:
            current = self._rows.get(row.key)
            if current is not None and current.seq == row.seq:
                del self._rows[row.key]
