from .journal_paths import (
    ACTIVE,
    sealed_logs,
    space_active,
    space_sealed_logs,
)
from .record_codec import decode
from .records import SPACES


class JournalReader:
    def __init__(self, volume):
        self.volume = volume

    def sealed(self, name):
        rows, _ = decode(self.volume.read(name))
        return rows

    def _recover_active(self, name):
        if not (self.volume.path / name).exists():
            return ()
        raw = self.volume.read(name)
        rows, valid = decode(raw, allow_tail=True)
        if valid != len(raw):
            # A short final append was never acknowledged; drop it so that
            # a later append starts from a clean frame boundary.
            self.volume.truncate(name, valid)
        return rows

    def recover(self):
        # Old shared journals first, then the per-space journals.
        for _, name in sealed_logs(self.volume.path):
            yield from self.sealed(name)
        yield from self._recover_active(ACTIVE)
        for space in SPACES:
            for _, name in space_sealed_logs(self.volume.path, space):
                yield from self.sealed(name)
            yield from self._recover_active(space_active(space))
