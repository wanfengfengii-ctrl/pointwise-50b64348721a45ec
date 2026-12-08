from .journal_paths import ACTIVE, sealed_logs
from .record_codec import decode


class JournalReader:
    def __init__(self, volume):
        self.volume = volume

    def sealed(self, name):
        rows, _ = decode(self.volume.read(name))
        return rows

    def recover(self):
        for _, name in sealed_logs(self.volume.path):
            yield from self.sealed(name)
        if not (self.volume.path / ACTIVE).exists():
            return
        raw = self.volume.read(ACTIVE)
        rows, valid = decode(raw, allow_tail=True)
        if valid != len(raw):
            self.volume.truncate(ACTIVE, valid)
        yield from rows
